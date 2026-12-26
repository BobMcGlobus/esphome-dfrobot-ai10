#include "dfrobot_ai10.h"

#include <algorithm>
#include <cinttypes>
#include <cstring>

namespace esphome {
namespace dfrobot_ai10 {

static const char *const TAG = "dfrobot_ai10";

static const uint32_t BOOT_DELAY_MS = 3000;       // Datasheet: the sensor needs 0.9 - 2.5 s after power-up
static const uint32_t RESET_TIMEOUT_MS = 1500;    // Per attempt
static const uint8_t RESET_ATTEMPTS = 3;
static const uint32_t COMMAND_TIMEOUT_MS = 3000;  // Commands that answer immediately
static const uint32_t USER_INFO_TIMEOUT_MS = 1000;
static const uint32_t REPLY_MARGIN_MS = 3000;     // Added to timeouts the sensor keeps itself
static const uint32_t STOP_SETTLE_MS = 1500;
static const uint32_t PARSER_TIMEOUT_MS = 250;
static const uint8_t VERIFY_CHUNK_S = 30;         // Longest single verify command, re-armed as needed
static const uint32_t REARM_DELAY_MS = 250;
static const uint32_t ERROR_RETRY_MS = 5000;
static const uint32_t REJECT_THROTTLE_MS = 3000;
static const uint32_t REJECT_REARM_MS = 2000;
static const uint16_t MAX_PAYLOAD = 280;
static const size_t MAX_QUEUE = 8;

static const uint8_t NID_FACE_LEFT = 0x0A;

/// Position hints while enrolling. The SEN0677 shares its command and result codes with a common family of
/// UART face modules; the state values follow that family's documentation. Unknown values are not reported.
static const char *state_to_hint(uint8_t state) {
  switch (state) {
    case 0x00:
    case 0x80:
      return "hold";
    case 1:
      return "not_visible";
    case 2:
      return "too_high";
    case 3:
      return "too_low";
    case 4:
      return "too_left";
    case 5:
      return "too_right";
    case 6:
      return "too_far";
    case 7:
      return "too_close";
    case 8:
    case 9:
    case 10:
      return "covered";
    default:
      return nullptr;
  }
}

/// Cut to the 31 bytes the sensor can store without splitting a UTF-8 character.
static std::string fit_name(const std::string &name) {
  if (name.size() <= MAX_NAME_LENGTH)
    return name;
  size_t end = MAX_NAME_LENGTH;
  while (end > 0 && (static_cast<uint8_t>(name[end]) & 0xC0) == 0x80)
    end--;
  return name.substr(0, end);
}

static std::string read_name(const uint8_t *data) {
  char name[33];
  memcpy(name, data, 32);
  name[32] = '\0';
  return std::string(name);
}

// ===== Component =====

void DFRobotAI10Component::setup() {
  this->set_timeout("boot", BOOT_DELAY_MS, [this]() {
    this->ready_ = true;
    this->refresh_users();
  });
}

void DFRobotAI10Component::dump_config() {
  ESP_LOGCONFIG(TAG, "DFRobot AI10 (SEN0677):");
  ESP_LOGCONFIG(TAG, "  Online: %s", YESNO(this->online_));
  ESP_LOGCONFIG(TAG, "  Enrolled users: %u", static_cast<unsigned>(this->users_.size()));
}

void DFRobotAI10Component::loop() {
  const uint32_t now = millis();

  if (this->parser_state_ != STATE_WAIT_SYNC_H && now - this->last_byte_ms_ > PARSER_TIMEOUT_MS) {
    // A lost byte must not swallow the packets that follow
    this->parser_state_ = STATE_WAIT_SYNC_H;
  }
  while (this->available()) {
    uint8_t byte;
    if (!this->read_byte(&byte))
      break;
    this->last_byte_ms_ = now;
    this->parse_byte_(byte);
  }

  if (!this->ready_)
    return;
  this->check_deadline_();
  this->schedule_();
}

// ===== Commands =====

void DFRobotAI10Component::start_recognition(uint32_t timeout, bool continuous) {
  if (!this->verify_wanted_) {
    this->clear_recognition_();
    this->retry_after_ms_ = 0;
  }
  this->verify_wanted_ = true;
  this->verify_continuous_ = continuous;
  this->verify_start_ = millis();
  this->verify_duration_ = timeout * 1000;
  ESP_LOGD(TAG, "Scan requested for %" PRIu32 " s (continuous=%d)", timeout, continuous);
}

void DFRobotAI10Component::stop_recognition() {
  ESP_LOGD(TAG, "Scan stop requested");
  this->verify_wanted_ = false;  // schedule_() stops a running verify
  this->clear_recognition_();
  this->queue_.erase(std::remove_if(this->queue_.begin(), this->queue_.end(),
                                    [](const Operation &op) { return op.op == Op::SCAN_QR; }),
                     this->queue_.end());
  if (this->active_.op == Op::SCAN_QR)
    this->begin_(Operation{Op::STOP});
}

void DFRobotAI10Component::enroll_user(uint8_t admin, const std::string &name, uint8_t timeout) {
  if (this->is_enrolling()) {
    ESP_LOGW(TAG, "Enrollment already running, ignoring '%s'", name.c_str());
    return;
  }
  if (name.empty()) {
    this->on_enroll_failed_.call(result_to_str(RES_FAILED_INVALID_PARAM));
    return;
  }
  Operation op;
  op.op = Op::ENROLL;
  op.admin = admin;
  op.name = fit_name(name);
  op.timeout = timeout;
  this->enqueue_(std::move(op));
}

void DFRobotAI10Component::cancel_enroll() {
  if (!this->is_enrolling())
    return;
  this->queue_.erase(std::remove_if(this->queue_.begin(), this->queue_.end(),
                                    [](const Operation &op) { return op.op == Op::ENROLL; }),
                     this->queue_.end());
  if (this->active_.op == Op::ENROLL)
    this->begin_(Operation{Op::STOP});
  this->on_enroll_failed_.call(result_to_str(RES_CANCELLED));
}

void DFRobotAI10Component::delete_user(uint16_t uid) {
  Operation op;
  op.op = Op::DELETE_USER;
  op.uid = uid;
  this->enqueue_(std::move(op));
}

void DFRobotAI10Component::delete_all_users() { this->enqueue_(Operation{Op::DELETE_ALL}); }

void DFRobotAI10Component::refresh_users() {
  for (const auto &op : this->queue_) {
    if (op.op == Op::LIST_USERS)
      return;
  }
  this->enqueue_(Operation{Op::LIST_USERS});
}

void DFRobotAI10Component::scan_qr_code(uint8_t timeout) {
  Operation op;
  op.op = Op::SCAN_QR;
  op.timeout = timeout;
  this->enqueue_(std::move(op));
}

void DFRobotAI10Component::send_reset() {
  const bool was_enrolling = this->is_enrolling();
  this->queue_.clear();
  this->verify_wanted_ = false;
  this->clear_recognition_();
  this->begin_(Operation{Op::STOP});
  if (was_enrolling)
    this->on_enroll_failed_.call(result_to_str(RES_CANCELLED));
}

bool DFRobotAI10Component::is_enrolling() const {
  if (this->active_.op == Op::ENROLL)
    return true;
  return std::any_of(this->queue_.begin(), this->queue_.end(),
                     [](const Operation &op) { return op.op == Op::ENROLL; });
}

// ===== Scheduler =====
//
// Every operation starts with a RESET; the command itself follows once the sensor confirmed it. Commands wait in a
// queue. Scanning is not queued: it is a standing wish that is paused for commands and resumed afterwards.

void DFRobotAI10Component::enqueue_(Operation op) {
  if (this->queue_.size() >= MAX_QUEUE) {
    ESP_LOGW(TAG, "Command queue full, dropping command");
    if (op.op == Op::ENROLL)
      this->on_enroll_failed_.call(result_to_str(RES_REJECTED));
    return;
  }
  this->queue_.push_back(std::move(op));
}

bool DFRobotAI10Component::verify_time_left_(uint32_t *ms) const {
  if (this->verify_duration_ == 0) {
    *ms = VERIFY_CHUNK_S * 1000UL;
    return true;
  }
  const uint32_t elapsed = millis() - this->verify_start_;
  if (elapsed >= this->verify_duration_)
    return false;
  *ms = this->verify_duration_ - elapsed;
  return true;
}

void DFRobotAI10Component::schedule_() {
  uint32_t left;
  if (this->verify_wanted_ && !this->verify_time_left_(&left)) {
    ESP_LOGD(TAG, "Scan time is over");
    this->verify_wanted_ = false;
  }

  if (this->active_.op != Op::NONE && this->active_.op != Op::VERIFY)
    return;
  if ((this->active_.op == Op::VERIFY || this->verify_on_sensor_) &&
      (!this->verify_wanted_ || !this->queue_.empty())) {
    // RESET alone does not end a running continuous verify, so it is always stopped explicitly
    this->begin_(Operation{Op::STOP});
    return;
  }
  if (this->active_.op == Op::VERIFY)
    return;

  if (!this->queue_.empty()) {
    Operation op = std::move(this->queue_.front());
    this->queue_.pop_front();
    this->begin_(std::move(op));
    return;
  }

  if (!this->verify_wanted_)
    return;
  if (this->retry_after_ms_ != 0) {
    if (millis() - this->retry_after_start_ < this->retry_after_ms_)
      return;
    this->retry_after_ms_ = 0;
  }
  Operation op;
  op.op = Op::VERIFY;
  op.timeout = std::min<uint32_t>((left + 999) / 1000, VERIFY_CHUNK_S);
  this->begin_(std::move(op));
}

void DFRobotAI10Component::begin_(Operation op) {
  this->active_ = std::move(op);
  this->phase_ = Phase::RESET;
  this->reset_attempts_ = 0;
  this->send_op_reset_();
}

void DFRobotAI10Component::send_op_reset_() {
  this->reset_attempts_++;
  const uint8_t data[] = {CMD_RESET, 0x00, 0x00};
  this->send_packet_(data, sizeof(data));
  this->set_deadline_(RESET_TIMEOUT_MS);
}

void DFRobotAI10Component::set_deadline_(uint32_t ms) {
  this->deadline_start_ = millis();
  this->deadline_ms_ = ms;
}

void DFRobotAI10Component::run_active_() {
  this->phase_ = Phase::RUN;
  const Operation &op = this->active_;

  switch (op.op) {
    case Op::VERIFY:
      this->rearm_if_silent_ = false;
      this->verify_on_sensor_ = true;
      this->send_verify_(this->verify_continuous_, op.timeout);
      this->set_deadline_(op.timeout * 1000UL + REPLY_MARGIN_MS);
      break;

    case Op::STOP:
      // There is no abort command. A one second one-shot verify replaces the running one and ends by itself.
      this->send_verify_(false, 1);
      this->phase_ = Phase::STOP_SETTLE;
      this->set_deadline_(STOP_SETTLE_MS);
      break;

    case Op::SCAN_QR: {
      const uint8_t data[] = {CMD_SCAN_QR_CODE, 0x00, 0x01, op.timeout};
      this->send_packet_(data, sizeof(data));
      this->set_deadline_(op.timeout * 1000UL + REPLY_MARGIN_MS);
      break;
    }

    case Op::ENROLL: {
      // admin(1) + name(32) + face direction(1) + timeout(1)
      uint8_t data[3 + 35] = {CMD_ENROLL_SINGLE, 0x00, 35};
      data[3] = op.admin;
      memcpy(&data[4], op.name.data(), std::min(op.name.size(), MAX_NAME_LENGTH));
      data[36] = 0x00;
      data[37] = op.timeout;
      this->last_hint_ = 0xFF;
      this->send_packet_(data, sizeof(data));
      this->set_deadline_(op.timeout * 1000UL + REPLY_MARGIN_MS);
      ESP_LOGI(TAG, "Enrolling '%s' (timeout %u s)", op.name.c_str(), op.timeout);
      break;
    }

    case Op::DELETE_USER: {
      const uint8_t data[] = {CMD_DEL_USER, 0x00, 0x02, static_cast<uint8_t>(op.uid >> 8),
                              static_cast<uint8_t>(op.uid & 0xFF)};
      this->send_packet_(data, sizeof(data));
      this->set_deadline_(COMMAND_TIMEOUT_MS);
      break;
    }

    case Op::DELETE_ALL: {
      const uint8_t data[] = {CMD_DEL_ALL_USER, 0x00, 0x00};
      this->send_packet_(data, sizeof(data));
      this->set_deadline_(COMMAND_TIMEOUT_MS);
      break;
    }

    case Op::LIST_USERS: {
      this->pending_uids_.clear();
      this->pending_users_.clear();
      this->pending_index_ = 0;
      const uint8_t data[] = {CMD_GET_ALL_USERID, 0x00, 0x01, 0x00};
      this->send_packet_(data, sizeof(data));
      this->set_deadline_(COMMAND_TIMEOUT_MS);
      break;
    }

    case Op::NONE:
      break;
  }
}

void DFRobotAI10Component::check_deadline_() {
  if (this->active_.op == Op::NONE || millis() - this->deadline_start_ < this->deadline_ms_)
    return;

  switch (this->phase_) {
    case Phase::RESET:
      if (this->reset_attempts_ < RESET_ATTEMPTS) {
        this->send_op_reset_();
        return;
      }
      if (this->online_ || this->last_result_ == 0xFF)
        ESP_LOGW(TAG, "Sensor does not respond");
      this->online_ = false;
      this->finish_(RES_NO_RESPONSE);
      return;

    case Phase::STOP_SETTLE: {
      const uint8_t data[] = {CMD_RESET, 0x00, 0x00};
      this->send_packet_(data, sizeof(data));
      this->finish_(RES_SUCCESS);
      return;
    }

    case Phase::RUN:
      if (this->active_.op == Op::LIST_USERS && this->pending_index_ < this->pending_uids_.size()) {
        // Better a user without a name than no list at all
        this->pending_users_.push_back(User{this->pending_uids_[this->pending_index_], "", false});
        this->pending_index_++;
        this->send_user_info_request_();
        return;
      }
      this->finish_(this->active_.op == Op::VERIFY ? RES_FAILED_TIMEOUT : RES_NO_RESPONSE);
      return;
  }
}

void DFRobotAI10Component::finish_(uint8_t result) {
  const Operation done = std::move(this->active_);
  this->active_ = Operation{};
  this->last_result_ = result;

  switch (done.op) {
    case Op::VERIFY:
      this->face_detected_ = false;
      if (!this->verify_continuous_)
        this->verify_wanted_ = false;
      this->retry_after_start_ = millis();
      this->retry_after_ms_ =
          (result == RES_FAILED_TIMEOUT || result == RES_ABORTED || result == RES_SUCCESS) ? REARM_DELAY_MS
                                                                                           : ERROR_RETRY_MS;
      break;

    case Op::STOP:
      this->verify_on_sensor_ = false;
      break;

    case Op::ENROLL:
      if (result != RES_SUCCESS) {
        ESP_LOGW(TAG, "Enrolling '%s' failed: %s", done.name.c_str(), result_to_str(result));
        this->on_enroll_failed_.call(result_to_str(result));
      }
      break;

    case Op::LIST_USERS:
      if (result == RES_SUCCESS) {
        this->users_ = std::move(this->pending_users_);
        this->pending_users_.clear();
        this->users_loaded_ = true;
        ESP_LOGI(TAG, "%u enrolled user(s)", static_cast<unsigned>(this->users_.size()));
        this->on_users_updated_.call();
      } else {
        ESP_LOGW(TAG, "Reading the user list failed: %s", result_to_str(result));
      }
      break;

    case Op::DELETE_USER:
    case Op::DELETE_ALL:
      if (result != RES_SUCCESS)
        ESP_LOGW(TAG, "Deleting failed: %s", result_to_str(result));
      break;

    default:
      break;
  }
}

// ===== Protocol: sending =====

void DFRobotAI10Component::send_packet_(const uint8_t *data, size_t len) {
  uint8_t checksum = 0;
  for (size_t i = 0; i < len; i++)
    checksum ^= data[i];
  const uint8_t sync[2] = {SYNC_H, SYNC_L};
  this->write_array(sync, sizeof(sync));
  this->write_array(data, len);
  this->write_byte(checksum);
  ESP_LOGV(TAG, "TX cmd=0x%02X len=%u", data[0], static_cast<unsigned>(len));
}

void DFRobotAI10Component::send_verify_(bool continuous, uint8_t timeout) {
  const uint8_t data[] = {CMD_VERIFY, 0x00, 0x02, static_cast<uint8_t>(continuous ? 1 : 0), timeout};
  this->send_packet_(data, sizeof(data));
}

void DFRobotAI10Component::send_user_info_request_() {
  if (this->pending_index_ >= this->pending_uids_.size()) {
    this->finish_(RES_SUCCESS);
    return;
  }
  const uint16_t uid = this->pending_uids_[this->pending_index_];
  const uint8_t data[] = {CMD_GET_USER_INFO, 0x00, 0x02, static_cast<uint8_t>(uid >> 8),
                          static_cast<uint8_t>(uid & 0xFF)};
  this->send_packet_(data, sizeof(data));
  this->set_deadline_(USER_INFO_TIMEOUT_MS);
}

// ===== Protocol: receiving =====
//
// [0xEF][0xAA][MsgID][LenH][LenL][payload...][XOR]

void DFRobotAI10Component::parse_byte_(uint8_t byte) {
  switch (this->parser_state_) {
    case STATE_WAIT_SYNC_H:
      if (byte == SYNC_H)
        this->parser_state_ = STATE_WAIT_SYNC_L;
      break;

    case STATE_WAIT_SYNC_L:
      if (byte == SYNC_L) {
        this->parser_state_ = STATE_READ_HEADER;
        this->header_pos_ = 0;
      } else if (byte != SYNC_H) {
        this->parser_state_ = STATE_WAIT_SYNC_H;
      }
      break;

    case STATE_READ_HEADER:
      this->header_buf_[this->header_pos_++] = byte;
      if (this->header_pos_ < 3)
        break;
      this->payload_len_ = (this->header_buf_[1] << 8) | this->header_buf_[2];
      this->payload_pos_ = 0;
      if (this->payload_len_ > MAX_PAYLOAD) {
        ESP_LOGW(TAG, "Payload too large (%u bytes), dropping packet", this->payload_len_);
        this->parser_state_ = STATE_WAIT_SYNC_H;
      } else {
        this->parser_state_ = STATE_READ_PAYLOAD;
      }
      break;

    case STATE_READ_PAYLOAD: {
      this->payload_buf_[this->payload_pos_++] = byte;
      if (this->payload_pos_ < this->payload_len_ + 1)
        break;
      this->parser_state_ = STATE_WAIT_SYNC_H;

      uint8_t checksum = 0;
      for (uint8_t b : this->header_buf_)
        checksum ^= b;
      for (uint16_t i = 0; i < this->payload_len_; i++)
        checksum ^= this->payload_buf_[i];
      if (checksum != this->payload_buf_[this->payload_len_]) {
        ESP_LOGW(TAG, "Checksum mismatch, dropping packet");
        break;
      }

      const uint8_t msg_id = this->header_buf_[0];
      if (msg_id == MID_REPLY) {
        this->handle_reply_(this->payload_buf_, this->payload_len_);
      } else if (msg_id == MID_NOTE) {
        this->handle_note_(this->payload_buf_, this->payload_len_);
      } else {
        ESP_LOGD(TAG, "Unknown message 0x%02X (%u bytes)", msg_id, this->payload_len_);
      }
      break;
    }
  }
}

void DFRobotAI10Component::handle_reply_(const uint8_t *payload, uint16_t len) {
  if (len < 2)
    return;
  const uint8_t cmd = payload[0];
  const uint8_t result = payload[1];
  const uint8_t *data = payload + 2;
  const uint16_t data_len = len - 2;

  if (!this->online_)
    ESP_LOGI(TAG, "Sensor is online");
  this->online_ = true;
  ESP_LOGD(TAG, "Reply cmd=0x%02X: %s", cmd, result_to_str(result));

  if (cmd == CMD_VERIFY && (result == RES_FAILED_TIMEOUT || result == RES_ABORTED))
    this->verify_on_sensor_ = false;

  if (this->active_.op == Op::NONE)
    return;

  if (this->phase_ == Phase::RESET) {
    // Anything but the confirmation belongs to an operation that is over
    if (cmd == CMD_RESET && result == RES_SUCCESS)
      this->run_active_();
    return;
  }

  if (this->phase_ == Phase::STOP_SETTLE) {
    // A match that slips in here was not asked for any more and must not count
    if (cmd == CMD_VERIFY && result != RES_SUCCESS)
      this->set_deadline_(0);
    return;
  }

  switch (this->active_.op) {
    case Op::VERIFY:
      if (cmd == CMD_VERIFY) {
        this->handle_verify_reply_(result, data, data_len);
      } else if (cmd == CMD_SCAN_QR_CODE && result == RES_SUCCESS) {
        this->handle_qr_(data, data_len);
      }
      break;

    case Op::SCAN_QR:
      if (cmd != CMD_SCAN_QR_CODE)
        break;
      this->finish_(result);
      if (result == RES_SUCCESS)
        this->handle_qr_(data, data_len);
      break;

    case Op::ENROLL: {
      if (cmd != CMD_ENROLL_SINGLE)
        break;
      if (result != RES_SUCCESS || data_len < 2) {
        this->finish_(result != RES_SUCCESS ? result : RES_FAILED_UNKNOWN);
        break;
      }
      const uint16_t uid = (data[0] << 8) | data[1];
      User user{uid, this->active_.name, this->active_.admin != 0};
      this->finish_(RES_SUCCESS);
      this->users_.erase(std::remove_if(this->users_.begin(), this->users_.end(),
                                        [uid](const User &u) { return u.uid == uid; }),
                         this->users_.end());
      this->users_.push_back(user);
      ESP_LOGI(TAG, "Enrolled '%s' as %s, uid %u", user.name.c_str(), type_to_str(user.type()), uid);
      this->on_enrolled_.call(user.name, uid);
      this->on_users_updated_.call();
      break;
    }

    case Op::DELETE_USER:
    case Op::DELETE_ALL: {
      const bool all = this->active_.op == Op::DELETE_ALL;
      if (cmd != (all ? CMD_DEL_ALL_USER : CMD_DEL_USER))
        break;
      const uint16_t uid = this->active_.uid;
      // "Unknown user" means it is gone, which is what was asked for
      const bool gone = result == RES_SUCCESS || result == RES_FAILED_UNKNOWN_USER;
      this->finish_(gone ? RES_SUCCESS : result);
      if (!gone)
        break;
      this->users_.erase(std::remove_if(this->users_.begin(), this->users_.end(),
                                        [uid, all](const User &u) { return all || u.uid == uid; }),
                         this->users_.end());
      this->on_users_updated_.call();
      break;
    }

    case Op::LIST_USERS:
      this->handle_list_reply_(cmd, result, data, data_len);
      break;

    default:
      break;
  }
}

void DFRobotAI10Component::handle_verify_reply_(uint8_t result, const uint8_t *data, uint16_t len) {
  if (!this->verify_wanted_)
    return;

  if (result == RES_SUCCESS) {
    // uid(2) + name(32) + admin(1)
    if (len < 35) {
      ESP_LOGW(TAG, "Match without user data ignored (%u bytes)", len);
      return;
    }
    this->last_uid_ = (data[0] << 8) | data[1];
    this->last_user_name_ = read_name(&data[2]);
    this->last_type_ = this->last_uid_ > MAX_FACE_UID ? TYPE_PALM : TYPE_FACE;
    this->last_result_ = result;
    this->recognized_ = true;
    ESP_LOGI(TAG, "Recognized '%s' (%s, uid %u)", this->last_user_name_.c_str(), type_to_str(this->last_type_),
             this->last_uid_);
    if (this->verify_continuous_) {
      this->rearm_if_silent_ = false;
      this->set_deadline_(this->active_.timeout * 1000UL + REPLY_MARGIN_MS);
    } else {
      this->verify_on_sensor_ = false;
      this->finish_(RES_SUCCESS);
    }
    this->on_recognized_.call(this->last_user_name_, this->last_uid_);
    return;
  }

  this->clear_recognition_();
  this->last_result_ = result;

  const bool rejected =
      result == RES_FAILED_UNKNOWN_USER || result == RES_FAILED_LIVE_CHECK || result == RES_REJECTED;
  if (!rejected || !this->verify_continuous_) {
    this->verify_on_sensor_ = false;
    this->finish_(result);
  } else {
    // Not every rejection ends a continuous verify. If nothing follows, it is started again.
    this->rearm_if_silent_ = true;
    this->set_deadline_(REJECT_REARM_MS);
  }

  if (!rejected)
    return;
  const uint32_t now = millis();
  if (result == this->last_reject_result_ && now - this->last_reject_ms_ < REJECT_THROTTLE_MS)
    return;
  this->last_reject_result_ = result;
  this->last_reject_ms_ = now;
  this->on_rejected_.call(result_to_str(result));
}

void DFRobotAI10Component::handle_list_reply_(uint8_t cmd, uint8_t result, const uint8_t *data, uint16_t len) {
  if (cmd == CMD_GET_ALL_USERID) {
    if (result != RES_SUCCESS || len < 1) {
      this->finish_(result != RES_SUCCESS ? result : RES_FAILED_UNKNOWN);
      return;
    }
    const uint8_t count = data[0];
    for (uint16_t i = 0; i < count && 2 + i * 2 < len; i++)
      this->pending_uids_.push_back((data[1 + i * 2] << 8) | data[2 + i * 2]);
    this->send_user_info_request_();
    return;
  }

  if (cmd != CMD_GET_USER_INFO || this->pending_index_ >= this->pending_uids_.size())
    return;
  User user{this->pending_uids_[this->pending_index_], "", false};
  if (result == RES_SUCCESS && len >= 35) {
    const uint16_t uid = (data[0] << 8) | data[1];
    if (uid != user.uid)
      return;  // Late answer to an earlier request
    user.name = read_name(&data[2]);
    user.admin = data[34] != 0;
  }
  this->pending_users_.push_back(std::move(user));
  this->pending_index_++;
  this->send_user_info_request_();
}

void DFRobotAI10Component::handle_qr_(const uint8_t *data, uint16_t len) {
  // The sensor pads the text with zero bytes
  const auto *end = static_cast<const uint8_t *>(memchr(data, 0, len));
  this->last_qr_data_ = std::string(reinterpret_cast<const char *>(data), end != nullptr ? end - data : len);
  if (this->last_qr_data_.empty())
    return;
  this->last_type_ = TYPE_QR;
  ESP_LOGI(TAG, "QR code read (%u characters)", static_cast<unsigned>(this->last_qr_data_.size()));
  this->on_qr_scanned_.call(this->last_qr_data_);
}

void DFRobotAI10Component::handle_note_(const uint8_t *payload, uint16_t len) {
  if (len >= 17) {
    // nid(1) + state(2) + left(2) + top(2) + right(2) + bottom(2) + yaw(2) + pitch(2) + roll(2)
    // All known states fit into one byte, so take whichever half is set
    const uint8_t state = payload[1] != 0 ? payload[1] : payload[2];
    this->face_detected_ = state == 0x00 || state == 0x80;
    ESP_LOGV(TAG, "Note nid=%u state=0x%02X", payload[0], state);

    if (this->active_.op == Op::VERIFY && this->phase_ == Phase::RUN && this->rearm_if_silent_)
      this->set_deadline_(REJECT_REARM_MS);  // Still looking at someone, no need to start again
    if (this->active_.op == Op::ENROLL && this->phase_ == Phase::RUN && state != this->last_hint_) {
      this->last_hint_ = state;
      const char *hint = state_to_hint(state);
      if (hint != nullptr)
        this->on_enroll_progress_.call(hint);
    }
    return;
  }

  if (len >= 2 && payload[0] == NID_FACE_LEFT && payload[1] == 0x00) {
    this->face_detected_ = false;
    this->recognized_ = false;
  }
}

void DFRobotAI10Component::clear_recognition_() {
  this->recognized_ = false;
  this->face_detected_ = false;
  this->last_uid_ = 0;
  this->last_user_name_.clear();
  this->last_type_ = TYPE_NONE;
}

// ===== Strings =====

const char *DFRobotAI10Component::type_to_str(RecognitionType type) {
  switch (type) {
    case TYPE_FACE:
      return "face";
    case TYPE_PALM:
      return "palm";
    case TYPE_QR:
      return "qr";
    default:
      return "none";
  }
}

const char *DFRobotAI10Component::result_to_str(uint8_t result) {
  switch (result) {
    case RES_SUCCESS:
      return "success";
    case RES_REJECTED:
      return "rejected";
    case RES_ABORTED:
      return "aborted";
    case RES_FAILED_CAMERA:
      return "camera_error";
    case RES_FAILED_INVALID_PARAM:
      return "invalid_parameter";
    case RES_FAILED_NO_MEMORY:
      return "no_memory";
    case RES_FAILED_UNKNOWN_USER:
      return "unknown_user";
    case RES_FAILED_MAX_USER:
      return "max_users";
    case RES_FAILED_FACE_ENROLLED:
      return "already_enrolled";
    case RES_FAILED_LIVE_CHECK:
      return "liveness_failed";
    case RES_FAILED_TIMEOUT:
      return "timeout";
    case RES_FAILED_DETECT_QR:
      return "qr_failed";
    case RES_NO_RESPONSE:
      return "no_response";
    case RES_CANCELLED:
      return "cancelled";
    default:
      return "unknown_error";
  }
}

}  // namespace dfrobot_ai10
}  // namespace esphome

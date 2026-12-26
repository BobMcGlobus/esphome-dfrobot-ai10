#pragma once

/*
 * DFRobot SEN0677 AI Binocular Vision Sensor - ESPHome External Component
 *
 * Protocol derived from the DFRobot_AI10 Arduino library (MIT License)
 * https://github.com/DFRobot/DFRobot_AI10
 */

#include "esphome/components/uart/uart.h"
#include "esphome/core/automation.h"
#include "esphome/core/component.h"
#include "esphome/core/log.h"

#include <deque>
#include <string>
#include <vector>

namespace esphome {
namespace dfrobot_ai10 {

// ===== Protocol constants =====
static const uint8_t SYNC_H = 0xEF;
static const uint8_t SYNC_L = 0xAA;

// Message IDs (sensor -> host)
static const uint8_t MID_REPLY = 0x00;  // Reply to a command
static const uint8_t MID_NOTE = 0x01;   // Notification (face position, state)

// Command IDs (host -> sensor)
static const uint8_t CMD_RESET = 0x10;
static const uint8_t CMD_VERIFY = 0x12;
static const uint8_t CMD_ENROLL_SINGLE = 0x1D;
static const uint8_t CMD_DEL_USER = 0x20;
static const uint8_t CMD_DEL_ALL_USER = 0x21;
static const uint8_t CMD_GET_USER_INFO = 0x22;
static const uint8_t CMD_GET_ALL_USERID = 0x24;
static const uint8_t CMD_SCAN_QR_CODE = 0x70;

// Result codes
static const uint8_t RES_SUCCESS = 0x00;
static const uint8_t RES_REJECTED = 0x01;
static const uint8_t RES_ABORTED = 0x02;
static const uint8_t RES_FAILED_CAMERA = 0x04;
static const uint8_t RES_FAILED_UNKNOWN = 0x05;
static const uint8_t RES_FAILED_INVALID_PARAM = 0x06;
static const uint8_t RES_FAILED_NO_MEMORY = 0x07;
static const uint8_t RES_FAILED_UNKNOWN_USER = 0x08;
static const uint8_t RES_FAILED_MAX_USER = 0x09;
static const uint8_t RES_FAILED_FACE_ENROLLED = 0x0A;
static const uint8_t RES_FAILED_LIVE_CHECK = 0x0C;
static const uint8_t RES_FAILED_TIMEOUT = 0x0D;
static const uint8_t RES_FAILED_DETECT_QR = 0x1A;
// Not sent by the sensor: used when a command ends without any reply / by request
static const uint8_t RES_NO_RESPONSE = 0xFE;
static const uint8_t RES_CANCELLED = 0xFD;

// UIDs above this value are palm veins, everything else is a face
static const uint16_t MAX_FACE_UID = 1000;
static const size_t MAX_NAME_LENGTH = 31;

enum RecognitionType : uint8_t {
  TYPE_NONE = 0,
  TYPE_FACE = 1,
  TYPE_PALM = 2,
  TYPE_QR = 3,
};

enum ParserState : uint8_t {
  STATE_WAIT_SYNC_H,
  STATE_WAIT_SYNC_L,
  STATE_READ_HEADER,
  STATE_READ_PAYLOAD,
};

/// Everything the sensor can be busy with. Only one operation runs at a time.
enum class Op : uint8_t {
  NONE,
  VERIFY,
  SCAN_QR,
  ENROLL,
  DELETE_USER,
  DELETE_ALL,
  LIST_USERS,
  STOP,
};

enum class Phase : uint8_t {
  RESET,        // RESET sent, waiting for the sensor to confirm
  RUN,          // The actual command was sent
  STOP_SETTLE,  // STOP only: short override verify is running out
};

struct Operation {
  Op op{Op::NONE};
  uint8_t timeout{0};
  uint8_t admin{0};
  uint16_t uid{0};
  std::string name;
};

struct User {
  uint16_t uid;
  std::string name;
  bool admin;
  RecognitionType type() const { return this->uid > MAX_FACE_UID ? TYPE_PALM : TYPE_FACE; }
};

class DFRobotAI10Component : public Component, public uart::UARTDevice {
 public:
  void setup() override;
  void loop() override;
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::DATA; }

  // ===== Commands =====
  /// Scan for faces/palms. With `continuous` the scan keeps going after a match until `timeout` is over.
  void start_recognition(uint32_t timeout, bool continuous);
  /// Scan until stop_recognition() is called, at most `max_seconds`. Re-arms the sensor when it gives up on its own.
  void start_session(uint32_t max_seconds) { this->start_recognition(max_seconds, true); }
  /// Stop scanning. Never interrupts a running enrollment.
  void stop_recognition();
  void enroll_user(uint8_t admin, const std::string &name, uint8_t timeout);
  void cancel_enroll();
  void delete_user(uint16_t uid);
  void delete_all_users();
  /// Read all enrolled users including their names.
  void refresh_users();
  void get_all_user_ids() { this->refresh_users(); }
  void scan_qr_code(uint8_t timeout);
  /// Abort whatever is going on and return the sensor to idle.
  void send_reset();

  // ===== State =====
  bool is_online() const { return this->online_; }
  bool is_scanning() const { return this->verify_wanted_; }
  bool is_enrolling() const;
  bool is_face_detected() const { return this->face_detected_; }
  bool is_recognized() const { return this->recognized_; }
  uint16_t get_last_uid() const { return this->last_uid_; }
  const std::string &get_last_user_name() const { return this->last_user_name_; }
  RecognitionType get_last_type() const { return this->last_type_; }
  uint8_t get_last_result() const { return this->last_result_; }
  const std::string &get_last_qr_data() const { return this->last_qr_data_; }
  /// True once the user list has been read from the sensor at least once.
  bool has_users() const { return this->users_loaded_; }
  const std::vector<User> &get_users() const { return this->users_; }
  size_t get_user_count() const { return this->users_.size(); }

  static const char *type_to_str(RecognitionType type);
  static const char *result_to_str(uint8_t result);

  // ===== Callbacks =====
  template<typename F> void add_on_recognized_callback(F &&f) { this->on_recognized_.add(std::forward<F>(f)); }
  template<typename F> void add_on_rejected_callback(F &&f) { this->on_rejected_.add(std::forward<F>(f)); }
  template<typename F> void add_on_qr_scanned_callback(F &&f) { this->on_qr_scanned_.add(std::forward<F>(f)); }
  template<typename F> void add_on_enroll_progress_callback(F &&f) { this->on_enroll_progress_.add(std::forward<F>(f)); }
  template<typename F> void add_on_enrolled_callback(F &&f) { this->on_enrolled_.add(std::forward<F>(f)); }
  template<typename F> void add_on_enroll_failed_callback(F &&f) { this->on_enroll_failed_.add(std::forward<F>(f)); }
  template<typename F> void add_on_users_updated_callback(F &&f) { this->on_users_updated_.add(std::forward<F>(f)); }

 protected:
  // Scheduler
  void enqueue_(Operation op);
  void schedule_();
  void begin_(Operation op);
  void send_op_reset_();
  void run_active_();
  void finish_(uint8_t result);
  void check_deadline_();
  void set_deadline_(uint32_t ms);
  bool verify_time_left_(uint32_t *ms) const;

  // Protocol
  void parse_byte_(uint8_t byte);
  void send_packet_(const uint8_t *data, size_t len);
  void send_verify_(bool continuous, uint8_t timeout);
  void send_user_info_request_();
  void handle_reply_(const uint8_t *payload, uint16_t len);
  void handle_note_(const uint8_t *payload, uint16_t len);
  void handle_verify_reply_(uint8_t result, const uint8_t *data, uint16_t len);
  void handle_list_reply_(uint8_t cmd, uint8_t result, const uint8_t *data, uint16_t len);
  void handle_qr_(const uint8_t *data, uint16_t len);
  void clear_recognition_();

  // Parser
  ParserState parser_state_{STATE_WAIT_SYNC_H};
  uint8_t header_buf_[3];
  uint8_t header_pos_{0};
  uint8_t payload_buf_[300];
  uint16_t payload_len_{0};
  uint16_t payload_pos_{0};
  uint32_t last_byte_ms_{0};

  // Scheduler
  std::deque<Operation> queue_;
  Operation active_;
  Phase phase_{Phase::RESET};
  uint8_t reset_attempts_{0};
  uint32_t deadline_start_{0};
  uint32_t deadline_ms_{0};
  bool ready_{false};

  // The scan is a wish, not a queue entry: it runs whenever nothing else has to
  bool verify_wanted_{false};
  bool verify_continuous_{false};
  bool rearm_if_silent_{false};
  bool verify_on_sensor_{false};  // The sensor may still be scanning, whatever we are doing
  uint32_t verify_start_{0};
  uint32_t verify_duration_{0};
  uint32_t retry_after_start_{0};
  uint32_t retry_after_ms_{0};

  // User list being read
  std::vector<uint16_t> pending_uids_;
  std::vector<User> pending_users_;
  size_t pending_index_{0};

  // Last known state
  std::vector<User> users_;
  bool users_loaded_{false};
  bool online_{false};
  bool recognized_{false};
  bool face_detected_{false};
  uint16_t last_uid_{0};
  std::string last_user_name_;
  RecognitionType last_type_{TYPE_NONE};
  uint8_t last_result_{0xFF};
  std::string last_qr_data_;
  uint8_t last_reject_result_{RES_SUCCESS};
  uint32_t last_reject_ms_{0};
  uint8_t last_hint_{0xFF};

  CallbackManager<void(std::string, uint16_t)> on_recognized_;
  CallbackManager<void(std::string)> on_rejected_;
  CallbackManager<void(std::string)> on_qr_scanned_;
  CallbackManager<void(std::string)> on_enroll_progress_;
  CallbackManager<void(std::string, uint16_t)> on_enrolled_;
  CallbackManager<void(std::string)> on_enroll_failed_;
  CallbackManager<void()> on_users_updated_;
};

// ===== Triggers =====
class RecognizedTrigger : public Trigger<std::string, uint16_t> {
 public:
  explicit RecognizedTrigger(DFRobotAI10Component *parent) {
    parent->add_on_recognized_callback([this](const std::string &name, uint16_t uid) { this->trigger(name, uid); });
  }
};

class RejectedTrigger : public Trigger<std::string> {
 public:
  explicit RejectedTrigger(DFRobotAI10Component *parent) {
    parent->add_on_rejected_callback([this](const std::string &reason) { this->trigger(reason); });
  }
};

class QRScannedTrigger : public Trigger<std::string> {
 public:
  explicit QRScannedTrigger(DFRobotAI10Component *parent) {
    parent->add_on_qr_scanned_callback([this](const std::string &data) { this->trigger(data); });
  }
};

class EnrollProgressTrigger : public Trigger<std::string> {
 public:
  explicit EnrollProgressTrigger(DFRobotAI10Component *parent) {
    parent->add_on_enroll_progress_callback([this](const std::string &hint) { this->trigger(hint); });
  }
};

class EnrolledTrigger : public Trigger<std::string, uint16_t> {
 public:
  explicit EnrolledTrigger(DFRobotAI10Component *parent) {
    parent->add_on_enrolled_callback([this](const std::string &name, uint16_t uid) { this->trigger(name, uid); });
  }
};

class EnrollFailedTrigger : public Trigger<std::string> {
 public:
  explicit EnrollFailedTrigger(DFRobotAI10Component *parent) {
    parent->add_on_enroll_failed_callback([this](const std::string &reason) { this->trigger(reason); });
  }
};

class UsersUpdatedTrigger : public Trigger<> {
 public:
  explicit UsersUpdatedTrigger(DFRobotAI10Component *parent) {
    parent->add_on_users_updated_callback([this]() { this->trigger(); });
  }
};

}  // namespace dfrobot_ai10
}  // namespace esphome

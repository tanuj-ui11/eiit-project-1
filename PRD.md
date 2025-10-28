# Product Requirements Document (PRD)
## Activity Tracking Device with ESP32 & MPU6050

---

## 1. Executive Summary

### Project Overview
Development of a wearable activity tracking device using ESP32 microcontroller and MPU6050 accelerometer to measure and display real-time movement metrics including steps, jumps, step length, and jump height.

### Project Goals
- Create an accurate, calibrated activity tracking system
- Implement dual connectivity (USB and Bluetooth)
- Provide real-time data visualization
- Enable cloud data upload capability
- Ensure accuracy for any user through calibration

### Success Metrics
- Accurate step counting (95%+ accuracy)
- Accurate jump detection (90%+ accuracy)
- Zero-drift when stationary
- Sub-second latency for data display
- Successful operation with uncalibrated users after calibration process

---

## 2. Project Timeline & Milestones

### Checkpoint 1: Hardware Integration & Basic Display (Due: Oct 28-30, 2025)
**Tasks 1-4**
- Hardware assembly with MPU6050
- USB data transmission
- Bluetooth data transmission
- Zero-drift filtering implementation

### Checkpoint 2: Step & Jump Detection (Due: Nov 11-13, 2025)
**Task 5**
- Step counting algorithm
- Jump detection algorithm
- Real-time count display
- User calibration for activity detection

### Checkpoint 3: Advanced Metrics (Due: Nov 25-27, 2025)
**Tasks 6-7**
- Step length calculation
- Jump height calculation
- User-specific calibration refinement

### Future Phase: Cloud Integration (TBD)
- Data upload to cloud storage
- Historical data tracking
- Dashboard visualization

---

## 3. Technical Requirements

### 3.1 Hardware Components

#### Primary Components
| Component | Specification | Purpose |
|-----------|--------------|---------|
| ESP32 | Development Board | Main microcontroller with WiFi/BT |
| MPU6050 | 6-axis IMU | Accelerometer + Gyroscope |
| PCB | Custom/Prototype Board | Component mounting |
| Berg Strips | Male/Female | Modular connections |
| Power Supply | LiPo/USB | Device power |

#### Connection Requirements
- I2C interface for MPU6050 (SDA, SCL)
- Soldered connections via berg strips for modularity
- USB cable for serial communication
- Bluetooth antenna (integrated in ESP32)

### 3.2 Software Requirements

#### Development Environment
- **IDE**: VSCode with Arduino/PlatformIO extensions
- **Programming Language**: C/C++ (Arduino framework)
- **Version Control**: Git (recommended)

#### Core Libraries
1. **MPU6050 Driver**: Adafruit_MPU6050 or MPU6050_light
2. **I2C Communication**: Wire.h
3. **Bluetooth**: BluetoothSerial.h (ESP32 native)
4. **USB Serial**: Serial (Arduino core)
5. **Filtering**: Custom or KalmanFilter library
6. **Math**: Arduino Math library for calculations

#### Data Processing Requirements
- **Sampling Rate**: 50-100 Hz (configurable)
- **Filtering**: Low-pass filter + complementary/Kalman filter
- **Zero-drift Compensation**: Automatic bias correction
- **Calibration Storage**: EEPROM/SPIFFS for user profiles

---

## 4. Functional Requirements

### FR1: Hardware Integration (Task 1)
**Priority**: P0
**Description**: Physical assembly and electrical connection of components

#### Acceptance Criteria
- [ ] MPU6050 soldered to PCB via berg strips
- [ ] ESP32 connected to PCB
- [ ] I2C communication verified (device address detection)
- [ ] Power supply stable and sufficient
- [ ] Physical assembly allows wearable placement

#### Technical Details
```
ESP32 Pins:
- GPIO 21 (SDA) → MPU6050 SDA
- GPIO 22 (SCL) → MPU6050 SCL
- 3.3V → MPU6050 VCC
- GND → MPU6050 GND
```

---

### FR2: USB Data Display (Task 2)
**Priority**: P0
**Description**: Real-time accelerometer data transmission via USB serial

#### Acceptance Criteria
- [ ] Serial communication at 115200 baud
- [ ] Display 3-axis acceleration (X, Y, Z) in m/s² or g
- [ ] Update rate: minimum 20 Hz
- [ ] Data format: human-readable or CSV
- [ ] Connection stability over extended periods

#### Data Format Example
```
Time(ms), AccX(g), AccY(g), AccZ(g)
1023, 0.02, -0.01, 1.00
1033, 0.03, 0.00, 0.99
```

---

### FR3: Bluetooth Data Display (Task 3)
**Priority**: P0
**Description**: Wireless data transmission via Bluetooth Classic/BLE

#### Acceptance Criteria
- [ ] Bluetooth pairing with PC/mobile device
- [ ] Same data format as USB transmission
- [ ] Latency < 100ms
- [ ] Automatic reconnection on connection loss
- [ ] Device discoverable with custom name

#### Implementation Notes
- Use Bluetooth Classic for simplicity (BluetoothSerial)
- Optional: BLE for lower power consumption
- Implement connection status LED/indicator

---

### FR4: Zero-Drift Filtering (Task 4)
**Priority**: P0
**Description**: Software filtering to eliminate noise and drift when stationary

#### Acceptance Criteria
- [ ] Stationary readings: < 0.02g deviation
- [ ] Automatic bias calibration on startup
- [ ] Continuous drift compensation
- [ ] Responsive to actual movement (no lag > 50ms)
- [ ] Temperature compensation (MPU6050 feature)

#### Filtering Strategy
1. **High-pass filter**: Remove DC bias and slow drift
2. **Low-pass filter**: Remove high-frequency noise
3. **Dead zone**: Threshold below which values are zeroed
4. **Complementary/Kalman filter**: Fuse accelerometer + gyroscope

#### Pseudo-code
```cpp
// Dead zone threshold
if (abs(accel_reading) < THRESHOLD) {
    accel_reading = 0;
}

// Running average for bias removal
bias = 0.99 * bias + 0.01 * accel_reading;
filtered = accel_reading - bias;
```

---

### FR5: Step & Jump Counting (Task 5)
**Priority**: P1
**Description**: Detect and count steps and jumps in real-time

#### Acceptance Criteria
- [ ] Step detection accuracy: 95%+ (validated against manual count)
- [ ] Jump detection accuracy: 90%+ (validated against manual count)
- [ ] No false positives during normal movement
- [ ] Display live counts on screen
- [ ] Counts persist during session (reset option)

#### Step Detection Algorithm
**Approach**: Peak detection on vertical acceleration
- Detect peaks above threshold (typically 1.2-1.5g)
- Minimum time between steps (debounce): 200-500ms
- Pattern recognition: accel spike → decel spike

#### Jump Detection Algorithm
**Approach**: Free-fall detection + landing impact
- Free-fall phase: total acceleration < 0.5g for > 100ms
- Landing impact: acceleration > 2.0g
- Minimum time between jumps: 500ms

#### Calibration Process
User performs:
1. **Walking calibration**: Walk 20 steps normally → system learns step pattern
2. **Jump calibration**: Perform 5 jumps → system learns jump pattern
3. Store calibration data in EEPROM with user profile

---

### FR6: Step Length Measurement (Task 6)
**Priority**: P1
**Description**: Calculate and display average step length

#### Acceptance Criteria
- [ ] Accuracy within ±10% of actual step length
- [ ] Calibration process for user's stride
- [ ] Display in meters or centimeters
- [ ] Update average over session

#### Calculation Method

**Option 1: Double Integration (Challenging)**
- Integrate acceleration → velocity → displacement
- Error accumulation is a major challenge
- Requires zero-velocity updates (ZUPT) during foot stance

**Option 2: Empirical Formula with Calibration (Recommended)**
```
Step Length = K × √(max_accel - min_accel)
```
Where K is user-specific calibration constant

**Option 3: Stride Frequency Method**
```
Step Length = Velocity / Step_Frequency
Velocity estimated from accelerometer signal characteristics
```

#### Calibration Process
1. User walks a known distance (e.g., 10 meters)
2. System counts steps and acceleration patterns
3. Calculate: K = Known_Distance / (Steps × √(accel_variation))
4. Store K in user profile

---

### FR7: Jump Height Measurement (Task 7)
**Priority**: P1
**Description**: Calculate and display jump height

#### Acceptance Criteria
- [ ] Accuracy within ±15% of actual jump height
- [ ] Display in centimeters
- [ ] Real-time calculation per jump
- [ ] Display average jump height

#### Calculation Method

**Option 1: Flight Time Method (Most Reliable)**
```
h = (1/2) × g × (t_flight / 2)²
```
Where:
- t_flight = time between takeoff and landing
- g = 9.81 m/s²
- Takeoff: acceleration drops < 0.5g (free fall)
- Landing: acceleration spikes > 2.0g (impact)

**Option 2: Velocity Integration**
```
h = v_takeoff² / (2 × g)
```
Where v_takeoff is calculated by integrating acceleration during jump preparation

#### Calibration Process
1. User performs jumps of known height (e.g., step onto 30cm platform)
2. System measures flight time and calculates height
3. Apply correction factor if systematic error exists
4. Store correction factor in user profile

---

## 5. User Journeys

### 5.1 First-Time User Setup

**Actor**: New User
**Goal**: Set up device and calibrate for accurate measurements

#### Journey Flow

```
┌─────────────────────────────────────────────────────────────┐
│ 1. HARDWARE SETUP                                           │
└─────────────────────────────────────────────────────────────┘
   ↓
   User receives device with ESP32 + MPU6050 assembled
   User attaches device to body (waist/ankle via strap)
   User powers on device via USB or battery

┌─────────────────────────────────────────────────────────────┐
│ 2. CONNECTIVITY SELECTION                                    │
└─────────────────────────────────────────────────────────────┘
   ↓
   Option A: USB Mode
   - Connect USB cable to computer
   - Open Serial Monitor (115200 baud)
   - See real-time data stream

   Option B: Bluetooth Mode
   - Open Bluetooth settings on phone/PC
   - Pair with "ESP32-ActivityTracker"
   - Open serial terminal app (e.g., Serial Bluetooth Terminal)
   - See real-time data stream

┌─────────────────────────────────────────────────────────────┐
│ 3. INITIAL CALIBRATION                                       │
└─────────────────────────────────────────────────────────────┘
   ↓
   Step 1: Zero Calibration
   - Place device on flat surface
   - Device reads: "Stay still for calibration..."
   - Wait 5 seconds
   - Device reads: "Zero calibration complete ✓"

   Step 2: Movement Calibration
   - Device reads: "Walk 20 steps at normal pace"
   - User walks 20 steps
   - Device reads: "Step calibration complete ✓"
   - Device reads: "Perform 5 jumps"
   - User performs 5 jumps
   - Device reads: "Jump calibration complete ✓"

   Step 3: Step Length Calibration
   - Device reads: "Walk 10 meters in straight line"
   - User walks exactly 10 meters
   - Press button or send command when done
   - Device reads: "Step length calibrated: 0.75m ✓"

   Step 4: Jump Height Calibration
   - Device reads: "Jump onto 30cm platform 3 times"
   - User performs calibration jumps
   - Device reads: "Jump height calibrated ✓"

┌─────────────────────────────────────────────────────────────┐
│ 4. READY FOR USE                                            │
└─────────────────────────────────────────────────────────────┘
   ↓
   Device displays:
   "--- Activity Tracker Ready ---
    Steps: 0
    Jumps: 0
    Avg Step Length: --
    Avg Jump Height: --"
```

---

### 5.2 Daily Activity Tracking

**Actor**: Calibrated User
**Goal**: Track daily steps and jumps during workout

#### Journey Flow

```
START
  ↓
┌─────────────────────────────────────────────────────────────┐
│ User puts on device                                         │
│ Powers on (Bluetooth mode for wireless freedom)            │
└─────────────────────────────────────────────────────────────┘
  ↓
┌─────────────────────────────────────────────────────────────┐
│ WALKING ACTIVITY                                            │
│                                                             │
│ Screen Display:                                             │
│ --------------------------------                            │
│ Steps: 1,247                                                │
│ Avg Step Length: 0.76m                                      │
│ Distance: 947m                                              │
│ Jumps: 0                                                    │
│ --------------------------------                            │
└─────────────────────────────────────────────────────────────┘
  ↓
┌─────────────────────────────────────────────────────────────┐
│ JUMPING EXERCISE                                            │
│                                                             │
│ User performs jump training                                 │
│ Screen updates in real-time:                                │
│ --------------------------------                            │
│ Steps: 1,247                                                │
│ Jumps: 12                                                   │
│ Avg Jump Height: 28cm                                       │
│ Max Jump: 34cm                                              │
│ --------------------------------                            │
└─────────────────────────────────────────────────────────────┘
  ↓
┌─────────────────────────────────────────────────────────────┐
│ STATIONARY PERIOD                                           │
│                                                             │
│ User rests - device shows zero acceleration                 │
│ No false step/jump counts registered                        │
└─────────────────────────────────────────────────────────────┘
  ↓
┌─────────────────────────────────────────────────────────────┐
│ SESSION END                                                 │
│                                                             │
│ User can:                                                   │
│ - View final statistics                                     │
│ - Reset counters for next session                           │
│ - Upload data to cloud (future feature)                     │
└─────────────────────────────────────────────────────────────┘
END
```

---

### 5.3 Evaluation with Random User

**Actor**: Evaluator with Random User
**Goal**: Verify device accuracy with uncalibrated person

#### Journey Flow

```
EVALUATION START
  ↓
┌─────────────────────────────────────────────────────────────┐
│ PHASE 1: QUICK CALIBRATION (< 5 minutes)                   │
└─────────────────────────────────────────────────────────────┘
  ↓
  Random user performs:
  1. Stay still for 5s → Zero calibration
  2. Walk 20 steps → Step detection calibration
  3. Perform 5 jumps → Jump detection calibration
  4. Walk 10m known distance → Step length calibration
  5. Jump on 30cm platform 3× → Jump height calibration

  System stores new user profile

┌─────────────────────────────────────────────────────────────┐
│ PHASE 2: STEP COUNT VALIDATION                             │
└─────────────────────────────────────────────────────────────┘
  ↓
  Evaluator asks user to walk 50 steps (manual count)
  Device displays: Steps = 48-52 (95%+ accuracy)
  ✓ PASS if within ±3 steps

┌─────────────────────────────────────────────────────────────┐
│ PHASE 3: JUMP COUNT VALIDATION                             │
└─────────────────────────────────────────────────────────────┘
  ↓
  Evaluator asks user to perform 10 jumps (manual count)
  Device displays: Jumps = 9-11 (90%+ accuracy)
  ✓ PASS if within ±1 jump

┌─────────────────────────────────────────────────────────────┐
│ PHASE 4: STEP LENGTH VALIDATION                            │
└─────────────────────────────────────────────────────────────┘
  ↓
  User walks exactly 20 meters (measured)
  Device displays: Distance = 18-22m
  ✓ PASS if within ±10%

┌─────────────────────────────────────────────────────────────┐
│ PHASE 5: JUMP HEIGHT VALIDATION                            │
└─────────────────────────────────────────────────────────────┘
  ↓
  User jumps onto 40cm platform (measured)
  Device displays: Jump Height = 36-44cm
  ✓ PASS if within ±15%

┌─────────────────────────────────────────────────────────────┐
│ PHASE 6: ZERO-DRIFT VALIDATION                             │
└─────────────────────────────────────────────────────────────┘
  ↓
  Device placed stationary for 30 seconds
  Display shows: AccX, AccY, AccZ ≈ 0.00g (< 0.02g)
  ✓ PASS if no drift

EVALUATION END → GRADE ASSIGNED
```

---

### 5.4 Developer Testing & Debugging

**Actor**: Developer (You)
**Goal**: Test, debug, and refine algorithms

#### Journey Flow

```
DEVELOPMENT CYCLE
  ↓
┌─────────────────────────────────────────────────────────────┐
│ 1. CODE & FLASH                                             │
│    - Write/modify code in VSCode                            │
│    - Compile and upload to ESP32                            │
└─────────────────────────────────────────────────────────────┘
  ↓
┌─────────────────────────────────────────────────────────────┐
│ 2. LIVE DATA MONITORING                                     │
│    - Serial plotter for real-time graphs                    │
│    - CSV logging for post-processing in Excel/Python        │
│    - Debug prints for algorithm states                      │
└─────────────────────────────────────────────────────────────┘
  ↓
┌─────────────────────────────────────────────────────────────┐
│ 3. ALGORITHM TUNING                                         │
│    - Adjust thresholds (step detection sensitivity)         │
│    - Modify filter parameters (smoothing vs responsiveness) │
│    - Refine calibration formulas                            │
└─────────────────────────────────────────────────────────────┘
  ↓
┌─────────────────────────────────────────────────────────────┐
│ 4. VALIDATION TESTS                                         │
│    - Perform controlled movements (known steps/jumps)       │
│    - Compare device output vs ground truth                  │
│    - Calculate accuracy metrics                             │
└─────────────────────────────────────────────────────────────┘
  ↓
┌─────────────────────────────────────────────────────────────┐
│ 5. ITERATE                                                  │
│    - If accuracy < target → Return to step 1                │
│    - If accuracy ≥ target → Move to next feature            │
└─────────────────────────────────────────────────────────────┘
  ↓
FEATURE COMPLETE
```

---

## 6. Non-Functional Requirements

### NFR1: Performance
- Data sampling rate: 50-100 Hz
- Display update rate: Minimum 10 Hz
- Algorithm processing: < 10ms per sample
- Bluetooth latency: < 100ms
- USB latency: < 50ms

### NFR2: Reliability
- Continuous operation: Minimum 2 hours on battery
- No crashes or hangs during normal operation
- Automatic recovery from sensor errors
- Data integrity during power loss (calibration saved)

### NFR3: Usability
- Calibration process: < 5 minutes for new user
- Clear on-screen instructions
- Intuitive data display format
- Minimal user interaction required during tracking

### NFR4: Accuracy
- Step count: 95%+ accuracy
- Jump count: 90%+ accuracy
- Step length: ±10% error
- Jump height: ±15% error
- Zero-drift: < 0.02g when stationary

### NFR5: Portability
- Wearable form factor (lightweight)
- Secure attachment to body
- Does not restrict movement
- Durable for athletic use

---

## 7. Data Models

### 7.1 Real-Time Sensor Data
```cpp
struct SensorData {
    unsigned long timestamp;  // milliseconds
    float accelX;             // g (gravity units)
    float accelY;
    float accelZ;
    float gyroX;              // degrees/second
    float gyroY;
    float gyroZ;
    float temperature;        // Celsius
};
```

### 7.2 Activity Metrics
```cpp
struct ActivityMetrics {
    unsigned int stepCount;
    unsigned int jumpCount;
    float avgStepLength;      // meters
    float totalDistance;      // meters
    float avgJumpHeight;      // centimeters
    float maxJumpHeight;      // centimeters
    unsigned long sessionDuration; // seconds
};
```

### 7.3 User Calibration Profile
```cpp
struct UserProfile {
    char userName[32];
    float stepThreshold;       // g
    float jumpThreshold;       // g
    float stepLengthCoeff;     // calibration constant K
    float jumpHeightCoeff;     // calibration constant
    float zeroOffsetX;         // bias offsets
    float zeroOffsetY;
    float zeroOffsetZ;
    unsigned long calibrationDate; // timestamp
};
```

---

## 8. Communication Protocols

### 8.1 USB Serial Format
```
# Human-Readable Mode
Time: 12345 ms | Acc: [0.02, -0.01, 1.00] g | Steps: 125 | Jumps: 3

# CSV Mode (for data logging)
timestamp,accelX,accelY,accelZ,steps,jumps,stepLength,jumpHeight
12345,0.02,-0.01,1.00,125,3,0.75,28.5
12355,0.03,0.00,0.99,125,3,0.75,28.5
```

### 8.2 Bluetooth Protocol
Same format as USB, with additional commands:
```
Commands (send from app to device):
- "RESET" → Reset counters
- "CALIBRATE_STEP" → Start step calibration
- "CALIBRATE_JUMP" → Start jump calibration
- "GET_STATUS" → Request current metrics

Responses:
- "OK" → Command acknowledged
- "ERROR: [message]" → Error occurred
- "STATUS: [JSON data]" → Metrics response
```

---

## 9. Error Handling

### 9.1 Sensor Errors
| Error | Detection | Recovery |
|-------|-----------|----------|
| MPU6050 not detected | I2C scan fails | Display error, retry every 5s |
| I2C communication error | Read timeout | Reset I2C bus, reinitialize |
| Invalid sensor readings | Out-of-range values | Discard sample, use previous |
| Sensor drift | Continuous offset | Re-run zero calibration |

### 9.2 Connectivity Errors
| Error | Detection | Recovery |
|-------|-----------|----------|
| Bluetooth disconnect | Connection status | Auto-reconnect with backoff |
| USB disconnect | Serial write fail | Buffer data until reconnect |
| Data overflow | Buffer full | Drop oldest samples |

---

## 10. Testing Strategy

### 10.1 Unit Tests (Manual)
- [ ] MPU6050 initialization
- [ ] I2C communication stability
- [ ] Raw sensor data reading
- [ ] Filter algorithms (zero input → zero output)
- [ ] Peak detection on synthetic data

### 10.2 Integration Tests
- [ ] USB data transmission
- [ ] Bluetooth pairing and data transmission
- [ ] Calibration data storage/retrieval (EEPROM)
- [ ] Full system startup sequence

### 10.3 Functional Tests
- [ ] Step counting accuracy (walk 100 steps)
- [ ] Jump counting accuracy (perform 20 jumps)
- [ ] Step length accuracy (walk known distance)
- [ ] Jump height accuracy (jump on measured platform)
- [ ] Zero-drift validation (stationary 1 minute)

### 10.4 Stress Tests
- [ ] Continuous operation (4 hours)
- [ ] Rapid movements (running, jumping jacks)
- [ ] Edge cases (shuffling, tiptoeing, single-leg hops)
- [ ] Multiple calibration cycles

---

## 11. Development Tools & Setup

### 11.1 Required Software
- **VSCode**: Primary IDE
- **PlatformIO Extension**: ESP32 development environment
- **Arduino Extension**: Alternative framework support
- **Serial Monitor**: Data visualization
- **Serial Plotter**: Real-time graphing

### 11.2 Required Libraries
```ini
# platformio.ini dependencies
lib_deps =
    adafruit/Adafruit MPU6050
    adafruit/Adafruit Unified Sensor
    adafruit/Adafruit BusIO
    Wire (built-in)
    BluetoothSerial (ESP32 core)
```

### 11.3 Hardware Tools
- Soldering iron and solder
- Multimeter (connectivity testing)
- Berg strips (male/female)
- PCB or breadboard
- USB cable (data + power)
- Battery pack (optional, for wireless operation)

---

## 12. Risks & Mitigation

| Risk | Impact | Likelihood | Mitigation |
|------|--------|------------|------------|
| Inaccurate step detection | High | Medium | Multiple algorithm iterations, extensive testing |
| Sensor drift over time | Medium | High | Periodic auto-calibration, temperature compensation |
| MPU6050 noise in movement | High | Medium | Advanced filtering (Kalman/complementary) |
| Bluetooth connectivity issues | Medium | Medium | Implement robust reconnection logic |
| Insufficient calibration time | Medium | Low | Design quick calibration process (< 5 min) |
| Double-integration error accumulation | High | High | Avoid pure integration; use empirical methods |
| Device comfort/wearability | Medium | Low | Ergonomic design, secure but non-restrictive |

---

## 13. Future Enhancements

### Phase 1 (Post-Evaluation)
- [ ] Cloud data upload (WiFi)
- [ ] Mobile app for visualization
- [ ] Battery level monitoring
- [ ] Low-power sleep modes

### Phase 2 (Advanced Features)
- [ ] Activity classification (walking, running, jumping)
- [ ] Calorie estimation
- [ ] Posture detection
- [ ] Fall detection (safety feature)

### Phase 3 (Scale)
- [ ] Multi-user profiles on device
- [ ] Gesture recognition
- [ ] Integration with fitness apps (Strava, Google Fit)
- [ ] Machine learning for improved accuracy

---

## 14. Bill of Materials (BOM)

| Item | Quantity | Est. Cost (INR) | Notes |
|------|----------|-----------------|-------|
| ESP32 Dev Board | 1 | 500-800 | Choose variant with BT |
| MPU6050 Module | 1 | 150-300 | GY-521 breakout common |
| PCB | 1 | 50-200 | Perfboard or custom |
| Berg Strips | 2 sets | 20-50 | Male + female |
| Jumper Wires | 10 | 50 | If not using PCB |
| USB Cable | 1 | 100 | Micro-USB or USB-C |
| Battery (optional) | 1 | 300-500 | LiPo 3.7V 1000mAh |
| Enclosure | 1 | 100-300 | 3D printed or plastic box |
| **Total** | - | **~1,270-2,400** | Approximate |

---

## 15. Documentation Deliverables

### For Evaluation
1. **Hardware Setup Guide**: Photos + wiring diagram
2. **Calibration Manual**: Step-by-step user instructions
3. **Source Code**: Commented and organized
4. **Test Results**: Accuracy metrics and validation data
5. **Demo Video**: Showing all features working

### For Development
1. **Architecture Diagram**: Software modules and data flow
2. **Algorithm Documentation**: Step/jump detection logic
3. **Troubleshooting Guide**: Common issues and fixes
4. **API Reference**: Bluetooth command protocol

---

## 16. Success Criteria Summary

### Checkpoint 1 ✓
- [ ] MPU6050 physically connected and reading data
- [ ] USB display showing real-time accelerometer values
- [ ] Bluetooth display showing real-time accelerometer values
- [ ] Zero readings when device is stationary

### Checkpoint 2 ✓
- [ ] Accurate step counting (95%+ accuracy)
- [ ] Accurate jump counting (90%+ accuracy)
- [ ] Calibration process functional

### Checkpoint 3 ✓
- [ ] Step length within ±10% accuracy
- [ ] Jump height within ±15% accuracy
- [ ] Random user can calibrate and use device successfully

### Final Evaluation ✓
- [ ] All features functional
- [ ] Meets accuracy requirements
- [ ] Clean, maintainable code
- [ ] Complete documentation

---

## 17. Contact & Support

**Project Manager**: [Your Name]
**Evaluation Dates**:
- Checkpoint 1: Oct 28 & 30, 2025
- Checkpoint 2: Nov 11 & 13, 2025
- Checkpoint 3: Nov 25 & 27, 2025

**Resources**:
- ESP32 Docs: https://docs.espressif.com/
- MPU6050 Datasheet: https://invensense.tdk.com/
- Arduino Reference: https://www.arduino.cc/reference/

---

**Document Version**: 1.0
**Last Updated**: October 28, 2025
**Status**: Active Development

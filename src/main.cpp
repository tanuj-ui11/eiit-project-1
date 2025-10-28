/**
 * Activity Tracker with ESP32 and MPU6050
 *
 * This is the main firmware file for the activity tracking device.
 *
 * Features:
 * - Task 1: MPU6050 accelerometer interface via I2C
 * - Task 2: USB Serial data display
 * - Task 3: Bluetooth data display
 * - Task 4: Zero-drift filtering
 * - Task 5: Step and jump counting
 * - Task 6: Step length measurement
 * - Task 7: Jump height measurement
 *
 * Hardware Connections:
 * - GPIO 21 (SDA) -> MPU6050 SDA
 * - GPIO 22 (SCL) -> MPU6050 SCL
 * - 3.3V -> MPU6050 VCC
 * - GND -> MPU6050 GND
 */

#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_MPU6050.h>
#include <Adafruit_Sensor.h>
#include <BluetoothSerial.h>

// ============================================================================
// CONFIGURATION
// ============================================================================

// I2C Pins
#define I2C_SDA 21
#define I2C_SCL 22

// Sampling rate
#define SAMPLE_RATE_HZ 100
#define SAMPLE_PERIOD_MS (1000 / SAMPLE_RATE_HZ)

// Filtering parameters
#define ZERO_THRESHOLD 0.02  // g units - values below this are considered zero
#define ALPHA_BIAS 0.001     // Bias removal filter coefficient (slow adaptation)
#define ALPHA_LPF 0.1        // Low-pass filter coefficient

// Activity detection thresholds (will be calibrated per user)
#define DEFAULT_STEP_THRESHOLD 1.3   // g
#define DEFAULT_JUMP_THRESHOLD 2.0   // g
#define DEFAULT_FREEFALL_THRESHOLD 0.5  // g
#define MIN_STEP_INTERVAL_MS 250     // Minimum time between steps
#define MIN_JUMP_INTERVAL_MS 500     // Minimum time between jumps

// ============================================================================
// GLOBAL VARIABLES
// ============================================================================

// Sensor object
Adafruit_MPU6050 mpu;

// Bluetooth Serial
BluetoothSerial SerialBT;

// Sensor data
struct SensorData {
    float accelX, accelY, accelZ;  // in g units
    float gyroX, gyroY, gyroZ;     // in rad/s
    float temperature;             // in Celsius
    unsigned long timestamp;       // in milliseconds
};

SensorData currentData;

// Filtering variables
float biasX = 0, biasY = 0, biasZ = 0;
float filteredX = 0, filteredY = 0, filteredZ = 0;

// Activity metrics
struct ActivityMetrics {
    unsigned int stepCount;
    unsigned int jumpCount;
    float avgStepLength;
    float totalDistance;
    float avgJumpHeight;
    float maxJumpHeight;
    unsigned long sessionStart;
};

ActivityMetrics metrics = {0, 0, 0.0, 0.0, 0.0, 0.0, 0};

// User calibration
struct UserProfile {
    float stepThreshold;
    float jumpThreshold;
    float freefallThreshold;
    float stepLengthCoeff;
    float jumpHeightCoeff;
};

UserProfile userProfile = {
    DEFAULT_STEP_THRESHOLD,
    DEFAULT_JUMP_THRESHOLD,
    DEFAULT_FREEFALL_THRESHOLD,
    0.75,  // Default step length in meters
    1.0    // Jump height correction factor
};

// Activity detection state
unsigned long lastStepTime = 0;
unsigned long lastJumpTime = 0;
bool inFreeFall = false;
unsigned long freeFallStartTime = 0;

// ============================================================================
// FUNCTION DECLARATIONS
// ============================================================================

void initMPU6050();
void initBluetooth();
void readSensorData();
void applyFiltering();
void detectStep();
void detectJump();
void displayData();
void displayDataBT();
void processSerialCommands();

// ============================================================================
// SETUP
// ============================================================================

void setup() {
    // Initialize Serial
    Serial.begin(115200);
    while (!Serial) {
        delay(10); // Wait for Serial to be ready
    }

    Serial.println("\n\n========================================");
    Serial.println("  Activity Tracker - ESP32 & MPU6050");
    Serial.println("========================================\n");

    // Initialize I2C
    Wire.begin(I2C_SDA, I2C_SCL);

    // Initialize MPU6050
    initMPU6050();

    // Initialize Bluetooth
    initBluetooth();

    // Record session start time
    metrics.sessionStart = millis();

    Serial.println("\n[READY] System initialized successfully!");
    Serial.println("Commands: RESET, CALIBRATE, STATUS");
    Serial.println("========================================\n");
}

// ============================================================================
// MAIN LOOP
// ============================================================================

void loop() {
    static unsigned long lastSampleTime = 0;
    unsigned long currentTime = millis();

    // Sample at fixed rate
    if (currentTime - lastSampleTime >= SAMPLE_PERIOD_MS) {
        lastSampleTime = currentTime;

        // Read sensor data
        readSensorData();

        // Apply filtering
        applyFiltering();

        // Detect activities
        detectStep();
        detectJump();

        // Display data (throttled to reduce clutter)
        static unsigned long lastDisplayTime = 0;
        if (currentTime - lastDisplayTime >= 100) {  // Update display at 10 Hz
            lastDisplayTime = currentTime;
            displayData();
            displayDataBT();
        }
    }

    // Process serial commands
    processSerialCommands();

    // Small delay to prevent watchdog issues
    delay(1);
}

// ============================================================================
// INITIALIZATION FUNCTIONS
// ============================================================================

void initMPU6050() {
    Serial.println("[INIT] Initializing MPU6050...");

    if (!mpu.begin()) {
        Serial.println("[ERROR] Failed to find MPU6050 chip!");
        Serial.println("Check wiring:");
        Serial.println("  - SDA -> GPIO 21");
        Serial.println("  - SCL -> GPIO 22");
        Serial.println("  - VCC -> 3.3V");
        Serial.println("  - GND -> GND");
        while (1) {
            delay(1000);
        }
    }

    Serial.println("[OK] MPU6050 Found!");

    // Configure MPU6050
    mpu.setAccelerometerRange(MPU6050_RANGE_8_G);
    mpu.setGyroRange(MPU6050_RANGE_500_DEG);
    mpu.setFilterBandwidth(MPU6050_BAND_21_HZ);

    Serial.println("[CONFIG] Accelerometer range: ±8G");
    Serial.println("[CONFIG] Gyroscope range: ±500°/s");
    Serial.println("[CONFIG] Filter bandwidth: 21 Hz");

    // Perform zero calibration
    Serial.println("\n[CALIBRATION] Zero calibration starting...");
    Serial.println("Please keep the device STATIONARY for 5 seconds...");

    delay(1000);  // Give user time to place device

    float sumX = 0, sumY = 0, sumZ = 0;
    int numSamples = 500;

    for (int i = 0; i < numSamples; i++) {
        sensors_event_t accel, gyro, temp;
        mpu.getEvent(&accel, &gyro, &temp);

        sumX += accel.acceleration.x;
        sumY += accel.acceleration.y;
        sumZ += accel.acceleration.z - 9.81;  // Remove gravity from Z

        delay(10);

        if (i % 100 == 0) {
            Serial.print(".");
        }
    }

    biasX = sumX / numSamples;
    biasY = sumY / numSamples;
    biasZ = sumZ / numSamples;

    Serial.println();
    Serial.printf("[OK] Zero calibration complete!\n");
    Serial.printf("  Bias X: %.3f g\n", biasX / 9.81);
    Serial.printf("  Bias Y: %.3f g\n", biasY / 9.81);
    Serial.printf("  Bias Z: %.3f g\n", biasZ / 9.81);
}

void initBluetooth() {
    Serial.println("\n[INIT] Initializing Bluetooth...");

    if (!SerialBT.begin("ESP32-ActivityTracker")) {
        Serial.println("[ERROR] Bluetooth initialization failed!");
        return;
    }

    Serial.println("[OK] Bluetooth initialized!");
    Serial.println("Device name: ESP32-ActivityTracker");
    Serial.println("You can now pair from your phone/computer");
}

// ============================================================================
// SENSOR READING
// ============================================================================

void readSensorData() {
    sensors_event_t accel, gyro, temp;
    mpu.getEvent(&accel, &gyro, &temp);

    currentData.timestamp = millis();

    // Convert to g units (9.81 m/s² = 1g)
    currentData.accelX = accel.acceleration.x / 9.81;
    currentData.accelY = accel.acceleration.y / 9.81;
    currentData.accelZ = accel.acceleration.z / 9.81;

    currentData.gyroX = gyro.gyro.x;
    currentData.gyroY = gyro.gyro.y;
    currentData.gyroZ = gyro.gyro.z;

    currentData.temperature = temp.temperature;
}

// ============================================================================
// FILTERING (TASK 4)
// ============================================================================

void applyFiltering() {
    // Remove bias (slowly adapting)
    biasX = (1 - ALPHA_BIAS) * biasX + ALPHA_BIAS * currentData.accelX;
    biasY = (1 - ALPHA_BIAS) * biasY + ALPHA_BIAS * currentData.accelY;
    biasZ = (1 - ALPHA_BIAS) * biasZ + ALPHA_BIAS * (currentData.accelZ - 1.0);  // Z should be ~1g when stationary

    float unbiasingX = currentData.accelX - biasX;
    float unbiasingY = currentData.accelY - biasY;
    float unbiasingZ = currentData.accelZ - 1.0 - biasZ;  // Remove gravity

    // Apply dead zone threshold
    if (abs(unbiasingX) < ZERO_THRESHOLD) unbiasingX = 0;
    if (abs(unbiasingY) < ZERO_THRESHOLD) unbiasingY = 0;
    if (abs(unbiasingZ) < ZERO_THRESHOLD) unbiasingZ = 0;

    // Low-pass filter for smoothing
    filteredX = (1 - ALPHA_LPF) * filteredX + ALPHA_LPF * unbiasingX;
    filteredY = (1 - ALPHA_LPF) * filteredY + ALPHA_LPF * unbiasingY;
    filteredZ = (1 - ALPHA_LPF) * filteredZ + ALPHA_LPF * unbiasingZ;
}

// ============================================================================
// ACTIVITY DETECTION (TASK 5, 6, 7)
// ============================================================================

void detectStep() {
    // Step detection based on vertical acceleration peak
    static float prevAccelZ = 0;
    static bool stepPending = false;

    unsigned long currentTime = millis();

    // Detect peak in vertical acceleration
    if (filteredZ > userProfile.stepThreshold && prevAccelZ <= userProfile.stepThreshold) {
        stepPending = true;
    }

    // Confirm step if minimum interval has passed
    if (stepPending && (currentTime - lastStepTime > MIN_STEP_INTERVAL_MS)) {
        metrics.stepCount++;
        lastStepTime = currentTime;
        stepPending = false;

        // Update distance (using calibrated step length)
        metrics.totalDistance = metrics.stepCount * userProfile.stepLengthCoeff;
        metrics.avgStepLength = userProfile.stepLengthCoeff;

        // Optional: Print step notification
        // Serial.printf("[STEP] Count: %d\n", metrics.stepCount);
    }

    prevAccelZ = filteredZ;
}

void detectJump() {
    // Jump detection based on free-fall + landing impact
    unsigned long currentTime = millis();

    // Calculate total acceleration magnitude
    float accelMag = sqrt(currentData.accelX * currentData.accelX +
                         currentData.accelY * currentData.accelY +
                         currentData.accelZ * currentData.accelZ);

    // Detect free fall (takeoff)
    if (!inFreeFall && accelMag < userProfile.freefallThreshold) {
        inFreeFall = true;
        freeFallStartTime = currentTime;
    }

    // Detect landing (high acceleration after free fall)
    if (inFreeFall && accelMag > userProfile.jumpThreshold) {
        unsigned long flightTime = currentTime - freeFallStartTime;

        // Confirm jump if minimum interval and reasonable flight time
        if ((currentTime - lastJumpTime > MIN_JUMP_INTERVAL_MS) && flightTime > 100 && flightTime < 2000) {
            metrics.jumpCount++;
            lastJumpTime = currentTime;

            // Calculate jump height using flight time method
            // h = (1/2) * g * (t/2)^2
            float flightTimeSec = flightTime / 1000.0;
            float jumpHeight = 0.5 * 9.81 * (flightTimeSec / 2.0) * (flightTimeSec / 2.0) * 100.0;  // in cm
            jumpHeight *= userProfile.jumpHeightCoeff;  // Apply calibration factor

            // Update metrics
            if (jumpHeight > metrics.maxJumpHeight) {
                metrics.maxJumpHeight = jumpHeight;
            }

            // Calculate running average
            metrics.avgJumpHeight = ((metrics.avgJumpHeight * (metrics.jumpCount - 1)) + jumpHeight) / metrics.jumpCount;

            // Optional: Print jump notification
            // Serial.printf("[JUMP] Count: %d, Height: %.1f cm\n", metrics.jumpCount, jumpHeight);
        }

        inFreeFall = false;
    }
}

// ============================================================================
// DATA DISPLAY (TASK 2 & 3)
// ============================================================================

void displayData() {
    // Display format: Time | Accel (filtered) | Steps | Jumps | Metrics
    Serial.printf("T:%6lu | Acc:[%+.2f,%+.2f,%+.2f]g | Steps:%4d | Jumps:%3d | StepLen:%.2fm | JumpH:%.1fcm (Max:%.1f)\n",
                  currentData.timestamp / 1000,  // seconds
                  filteredX, filteredY, filteredZ,
                  metrics.stepCount,
                  metrics.jumpCount,
                  metrics.avgStepLength,
                  metrics.avgJumpHeight,
                  metrics.maxJumpHeight);
}

void displayDataBT() {
    // Same data over Bluetooth
    if (SerialBT.hasClient()) {
        SerialBT.printf("T:%6lu | Acc:[%+.2f,%+.2f,%+.2f]g | Steps:%4d | Jumps:%3d | StepLen:%.2fm | JumpH:%.1fcm (Max:%.1f)\n",
                      currentData.timestamp / 1000,
                      filteredX, filteredY, filteredZ,
                      metrics.stepCount,
                      metrics.jumpCount,
                      metrics.avgStepLength,
                      metrics.avgJumpHeight,
                      metrics.maxJumpHeight);
    }
}

// ============================================================================
// COMMAND PROCESSING
// ============================================================================

void processSerialCommands() {
    // Check USB Serial
    if (Serial.available()) {
        String command = Serial.readStringUntil('\n');
        command.trim();
        handleCommand(command);
    }

    // Check Bluetooth Serial
    if (SerialBT.available()) {
        String command = SerialBT.readStringUntil('\n');
        command.trim();
        handleCommand(command);
    }
}

void handleCommand(String cmd) {
    cmd.toUpperCase();

    if (cmd == "RESET") {
        metrics.stepCount = 0;
        metrics.jumpCount = 0;
        metrics.totalDistance = 0;
        metrics.avgJumpHeight = 0;
        metrics.maxJumpHeight = 0;
        metrics.sessionStart = millis();

        Serial.println("\n[CMD] Metrics reset!");
        SerialBT.println("[CMD] Metrics reset!");

    } else if (cmd == "STATUS") {
        unsigned long sessionTime = (millis() - metrics.sessionStart) / 1000;

        Serial.println("\n========== STATUS ==========");
        Serial.printf("Session time: %lu seconds\n", sessionTime);
        Serial.printf("Steps: %d\n", metrics.stepCount);
        Serial.printf("Jumps: %d\n", metrics.jumpCount);
        Serial.printf("Distance: %.2f m\n", metrics.totalDistance);
        Serial.printf("Avg Step Length: %.2f m\n", metrics.avgStepLength);
        Serial.printf("Avg Jump Height: %.1f cm\n", metrics.avgJumpHeight);
        Serial.printf("Max Jump Height: %.1f cm\n", metrics.maxJumpHeight);
        Serial.println("============================\n");

    } else if (cmd == "CALIBRATE") {
        Serial.println("\n[CALIBRATE] Calibration mode not yet implemented");
        Serial.println("This will be added for Checkpoint 2 & 3");

    } else if (cmd.startsWith("HELP")) {
        Serial.println("\n========== COMMANDS ==========");
        Serial.println("RESET      - Reset all counters");
        Serial.println("STATUS     - Display current metrics");
        Serial.println("CALIBRATE  - Start calibration process");
        Serial.println("HELP       - Show this help message");
        Serial.println("==============================\n");

    } else if (cmd.length() > 0) {
        Serial.printf("[CMD] Unknown command: %s\n", cmd.c_str());
        Serial.println("Type HELP for available commands");
    }
}

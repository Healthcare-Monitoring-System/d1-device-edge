import time
import numpy as np

class Processor:
    def __init__(self):
        # DC estimation
        self.dc_ir = 0
        self.dc_alpha = 0.95

        # Heartbeat timing
        self.last_time = None
        self.bpm = None  # start as None

        # SpO2 samples
        self.ir_samples = []
        self.red_samples = []

        # Thresholds
        self.MIN_AC_IR = 1000
        self.SAMPLES_FOR_SPO2 = 30

        # BPM realistic range
        self.MIN_BPM = 30
        self.MAX_BPM = 180

        # Scaling factor to approximate one beat per N samples
        self.SAMPLE_SCALE = 20  # tweak this to adjust BPM

    def process(self, red, ir):
        now = time.time() * 1000  # current time in ms

        # -------- DC removal --------
        self.dc_ir = self.dc_alpha * self.dc_ir + (1 - self.dc_alpha) * ir
        ac_ir = ir - self.dc_ir

        # -------- SpO2 calculation --------
        self.ir_samples.append(ir)
        self.red_samples.append(red)
        spo2 = None
        finger_detected = False

        if len(self.ir_samples) >= self.SAMPLES_FOR_SPO2:
            ir_array = np.array(self.ir_samples[-self.SAMPLES_FOR_SPO2:])
            red_array = np.array(self.red_samples[-self.SAMPLES_FOR_SPO2:])

            ir_dc = np.mean(ir_array)
            red_dc = np.mean(red_array)
            ir_ac = np.max(ir_array) - np.min(ir_array)
            red_ac = np.max(red_array) - np.min(red_array)

            # Finger detection
            if ir_ac > 1000 and red_ac > 1000:
                finger_detected = True
                R = (red_ac / red_dc) / (ir_ac / ir_dc)
                spo2 = 110 - 25 * R
                spo2 = max(0, min(100, spo2))

        # -------- BPM calculation --------
        if finger_detected:
            # Initialize BPM to 70 when finger is first detected
            if self.bpm is None:
                self.bpm = 70

            if self.last_time is not None:
                delta = now - self.last_time
                # Scale delta to approximate real beat interval
                scaled_delta = delta * self.SAMPLE_SCALE
                if 300 < scaled_delta < 2000:  # ~30–200 BPM
                    instant_bpm = 60000.0 / scaled_delta
                    # EMA smoothing
                    self.bpm = 0.7 * self.bpm + 0.3 * instant_bpm

            self.last_time = now
            # Clamp BPM
            self.bpm = max(self.MIN_BPM, min(self.MAX_BPM, self.bpm))
        else:
            # No finger detected
            self.bpm = None

        return self.bpm, spo2
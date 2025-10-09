# hand_detect_fast.py  (versión optimizada para más FPS)
import mediapipe as mp
import cv2
import time
from collections import deque
import math
import socket
import threading

# -------------------- Config rápida --------------------
PROC_W, PROC_H = 320, 240   # resolución para procesamiento (baja = más FPS)
MAX_TRACK_LEN = 6
MOVE_THRESHOLD = 12
SMOOTHING = 0.6

# UDP
UDP_IP = "127.0.0.1"
UDP_PORT = 5005
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

def notify_jump():
    try:
        sock.sendto(b"JUMP", (UDP_IP, UDP_PORT))
    except Exception as e:
        print("Error enviando UDP:", e)

# -------------------- MediaPipe setup (ligero) --------------------
mp_hands = mp.solutions.hands
mp_drawing = mp.solutions.drawing_utils
mp_styles = mp.solutions.drawing_styles

# -------------------- Utils --------------------
def fingers_up(hand_landmarks, hand_label):
    h = hand_landmarks
    fingers = []
    # thumb different test
    if hand_label == "Right":
        fingers.append(h.landmark[4].x < h.landmark[3].x)
    else:
        fingers.append(h.landmark[4].x > h.landmark[3].x)
    # other fingers: tip y < pip y
    fingers.append(h.landmark[8].y < h.landmark[6].y)
    fingers.append(h.landmark[12].y < h.landmark[10].y)
    fingers.append(h.landmark[16].y < h.landmark[14].y)
    fingers.append(h.landmark[20].y < h.landmark[18].y)
    return sum(fingers), fingers

# -------------------- Threaded camera capture --------------------
class CamThread:
    def __init__(self, src=0, width=640, height=480):
        self.cap = cv2.VideoCapture(src, cv2.CAP_DSHOW) if hasattr(cv2, 'CAP_DSHOW') else cv2.VideoCapture(src)
        # try to set a larger capture size (driver dependent)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.frame = None
        self.lock = threading.Lock()
        self.stopped = False

    def start(self):
        t = threading.Thread(target=self._capture_loop, daemon=True)
        t.start()
        return self

    def _capture_loop(self):
        while not self.stopped:
            ret, f = self.cap.read()
            if not ret:
                time.sleep(0.01)
                continue
            with self.lock:
                self.frame = f

    def read(self):
        with self.lock:
            return None if self.frame is None else self.frame.copy()

    def stop(self):
        self.stopped = True
        try:
            self.cap.release()
        except:
            pass

# -------------------- Main (optimizado) --------------------
def main():
    cam = CamThread(src=0, width=640, height=480).start()  # captura en hilo
    time.sleep(0.2)  # dejar que el hilo capture un frame

    last_pos = None
    smoothed_pos = None
    trail = deque(maxlen=MAX_TRACK_LEN)
    prev_time = time.time()
    prev_hand_open = False

    # Config del modelo: ligero
    with mp_hands.Hands(
        static_image_mode=False,
        max_num_hands=1,        # por defecto 1 mano: más rápido
        model_complexity=0,     # 0 -> modelo ligero
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5
    ) as hands:

        while True:
            frame = cam.read()
            if frame is None:
                time.sleep(0.001)
                continue

            # Mirror / reducir tamaño para procesar
            frame = cv2.flip(frame, 1)
            small = cv2.resize(frame, (PROC_W, PROC_H))
            h, w = PROC_H, PROC_W

            # Procesamiento en la versión pequeña (RGB)
            rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
            rgb.flags.writeable = False
            results = hands.process(rgb)
            rgb.flags.writeable = True

            # calcular FPS sobre frames procesados
            curr_time = time.time()
            fps = 1 / (curr_time - prev_time) if (curr_time - prev_time) > 0 else 0
            prev_time = curr_time

            detected_open = False

            if results.multi_hand_landmarks:
                # solo 1 mano (por configuración), iteramos por seguridad si hay >1
                for hand_landmarks, handedness in zip(results.multi_hand_landmarks, results.multi_handedness):
                    label = handedness.classification[0].label  # 'Left'/'Right'

                    # Opcional: dibujar landmarks ligeros (desactivar para más FPS)
                    # mp_drawing.draw_landmarks(small, hand_landmarks, mp_hands.HAND_CONNECTIONS,
                    #                           mp_styles.get_default_hand_landmarks_style(),
                    #                           mp_styles.get_default_hand_connections_style())

                    # coordenadas del índice en la imagen pequeña
                    ix = int(hand_landmarks.landmark[8].x * w)
                    iy = int(hand_landmarks.landmark[8].y * h)

                    # smoothing
                    nonlocal_smoothed = False
                    if smoothed_pos is None:
                        smoothed_pos = (ix, iy)
                    else:
                        sx = int(smoothed_pos[0] * (1 - SMOOTHING) + ix * SMOOTHING)
                        sy = int(smoothed_pos[1] * (1 - SMOOTHING) + iy * SMOOTHING)
                        smoothed_pos = (sx, sy)

                    trail.append(smoothed_pos)

                    # dibujar rastro mínimo (opcional - la costosa llamada circle es pequeña aquí)
                    for i, p in enumerate(trail):
                        cv2.circle(small, p, 3, (0, 150, 255), -1)

                    if last_pos is not None:
                        dx = smoothed_pos[0] - last_pos[0]
                        dy = smoothed_pos[1] - last_pos[1]
                        dist = math.hypot(dx, dy)
                        if dist > MOVE_THRESHOLD:
                            # no imprimimos por defecto para ahorrar tiempo, solo texto en pantalla
                            dir_text = ""
                            if abs(dx) > abs(dy):
                                dir_text = "Derecha" if dx > 0 else "Izquierda"
                            else:
                                dir_text = "Abajo" if dy > 0 else "Arriba"
                            cv2.putText(small, f"Movimiento: {dir_text}", (6, 18),
                                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,200,0), 1)

                    last_pos = smoothed_pos

                    # contar dedos (sobre landmarks normalizados)
                    cnt, fingers = fingers_up(hand_landmarks, label)
                    cv2.putText(small, f"Dedos: {cnt}", (6, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,255,255), 1)

                    if cnt >= 4:
                        detected_open = True
                        cv2.putText(small, "Mano abierta", (6, 54), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,200,0), 1)

            else:
                # limpiar si no hay manos detectadas
                trail.clear()
                last_pos = None
                smoothed_pos = None

            # rising edge: cerrada -> abierta
            if detected_open and not prev_hand_open:
                notify_jump()
                # print opcional para debug
                print("NOTIFY JUMP enviado")
            prev_hand_open = detected_open

            # mostrar FPS y la ventana con la imagen pequeña (más rápida)
            cv2.putText(small, f"FPS:{int(fps)}", (PROC_W-80, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,255,0), 1)
            cv2.imshow("MP Hands (fast)", small)

            k = cv2.waitKey(1) & 0xFF
            if k == 27 or k == ord('q'):
                break

    cam.stop()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()

# voice_launcher.py"
"programa reconocimiento de voz version 1.4"
import speech_recognition as sr
import subprocess
import sys
import threading
import time
import queue
import os
import platform

# ================= CONFIG  ============== #configuraciones 1.4 copiado de una parte del codigo de flappy kids porque me dio pereza hacer otro
GAME_SCRIPT = "Flappy_kids.py"   # archivo del juego
HAND_SCRIPT = "handsCommand.py"  # archivo del script de manos
LANG = "es-ES"                   # idioma para recognize_google
PHRASE_TIME_LIMIT = 4            # segundos por frase
AUDIO_SAVE_PATH = "audios"       # carpeta donde se guardan audios
MIC_DEVICE_INDEX = 3             # tu mic (índice 3 según tu prueba)
# ==========================================

# Colas y variables globales
cmd_q = queue.Queue()
tts_q = queue.Queue()
tts_stop_event = threading.Event()

game_proc = None
hand_proc = None
proc_lock = threading.Lock()

# Crear carpeta de audios si no existe la mierda esa
os.makedirs(AUDIO_SAVE_PATH, exist_ok=True)
    

# -------------------- TTS: fallback del sistema --------------------
def system_tts_fallback(text):
    """Fallback cross-platform: macOS 'say', Linux 'espeak', Windows PowerShell SAPI.""" "ajuste depronto no funcione"
    system = platform.system()
    try:
        if system == "Darwin":  # macOS
            subprocess.run(["say", text])
            return True
        elif system == "Linux":
            # intenta espeak
            subprocess.run(["espeak", text])
            return True
        elif system == "Windows":
            # PowerShell SAPI
            ps = f'''Add-Type -AssemblyName System.speech; (New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak("{text}")'''
            subprocess.run(["powershell", "-Command", ps], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
    except Exception as e:
        print("Fallback TTS error:", e)
    return False


# -------------------- Hilo TTS -------------------- //suoporte pyttsx3 si está disponible
def tts_worker(tts_queue, stop_event):
    """
    Hilo que inicializa pyttsx3 (si disponible) y consume tts_queue.
    Si pyttsx3 falla, usa sistema fallback (espeak/say/PowerShell).
    """
    try:
        import pyttsx3
    except Exception as e:
        print("pyttsx3 no disponible:", e)
        pytt_engine = None
    else:
        try:
            pytt_engine = pyttsx3.init()
            pytt_engine.setProperty("rate", 170)
            pytt_engine.setProperty("volume", 0.9)
            print("TTS: pyttsx3 inicializado correctamente en hilo TTS.")
        except Exception as e:
            print("Error inicializando pyttsx3:", e)
            pytt_engine = None

    if pytt_engine is None:
        print("TTS: usando fallback del sistema (espeak/say/PowerShell).")

    while not stop_event.is_set():
        try:
            text = tts_queue.get(timeout=0.2)
        except queue.Empty:
            continue

        if text is None:
            continue

        print(f"[TTS] procesando: {text!r}")
        try:
            if pytt_engine is not None:
                try:
                    pytt_engine.say(text)
                    pytt_engine.runAndWait()
                except Exception as e:
                    print("Error durante pyttsx3.runAndWait():", e)
                    # intentar fallback del sistema
                    system_tts_fallback(text)
            else:
                system_tts_fallback(text)
        except Exception as e:
            print("Error reproduciendo TTS:", e)

    # cleanup pyttsx3
    try:
        if pytt_engine is not None:
            pytt_engine.stop()
    except Exception:
        pass
    print("TTS thread finalizado.")


# iniciar hilo TTS (daemon)
tts_thread = threading.Thread(target=tts_worker, args=(tts_q, tts_stop_event), daemon=True)
tts_thread.start()


def speak(text):
    """Encola texto para que el hilo TTS lo reproduzca."""
    try:
        tts_q.put_nowait(text)
        print(f"[speak] encolado: {text!r}")
    except queue.Full:
        print("Cola TTS llena; texto descartado:", text)


def shutdown_tts():
    """Pide finalización del hilo TTS y libera recursos."""
    tts_stop_event.set()
    try:
        tts_q.put_nowait(None)
    except Exception:
        pass
    time.sleep(0.10)


# -------------------- Mensaje de bienvenida --------------------
def welcome_message():
    
    speak("Bienvenido a Flappy Kids Hand Edition. En este juego podrás saltar con tus manos y controlarlo con tu voz. Di 'play' para comenzar el juego, 'stop' para detenerlo o 'exit' para salir del lanzador.")
    print("[INFO] Mensaje de bienvenida encolado.")


# -------------------- Lanzar y detener procesos --------------------
def launch_game():
    """Inicia el juego (Flappy_kids.py) y el script de manos (handsCommand.py)."""
    global game_proc, hand_proc
    # Confirmación por voz primero (no bloqueante)
    speak("Comando play recibido. Iniciando juego y control de manos.")
    # aun hay bugs, comentario para corregir
    time.sleep(0.35)

    with proc_lock:
        # lanzar juego
        if game_proc is None or game_proc.poll() is not None:
            try:
                game_proc = subprocess.Popen([sys.executable, GAME_SCRIPT])
                print("Juego lanzado (PID):", game_proc.pid)
                speak("Juego iniciado. ¡Diviértete!")
            except FileNotFoundError:
                print(f"ERROR: no se encontró '{GAME_SCRIPT}' en {os.getcwd()}")
                speak("Error. No encontré el archivo del juego.")
        else:
            print("El juego ya está corriendo.")

        # lanzar hand script
        if hand_proc is None or hand_proc.poll() is not None:
            try:
                hand_proc = subprocess.Popen([sys.executable, HAND_SCRIPT])
                print("Hand script lanzado (PID):", hand_proc.pid)
            except FileNotFoundError:
                print(f"ERROR: no se encontró '{HAND_SCRIPT}' en {os.getcwd()}")
                speak("Error. No encontré el archivo de control de manos.")


def stop_game():
    """Detiene ambos procesos si están corriendo."""
    global game_proc, hand_proc
    # avisar por voz primero
    speak("Comando stop recibido. Deteniendo el juego y el control de manos.")
    time.sleep(0.22)

    with proc_lock:
        # detener game_proc
        if game_proc is not None and game_proc.poll() is None:
            print("Deteniendo juego...")
            try:
                game_proc.terminate()
                game_proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                print("El juego no respondió; matando proceso.")
                try:
                    game_proc.kill()
                except Exception as e:
                    print("Error matando juego:", e)
            except Exception as e:
                print("Error deteniendo juego:", e)
            finally:
                game_proc = None
        else:
            print("No hay juego en ejecución.")

        # detener hand_proc
        if hand_proc is not None and hand_proc.poll() is None:
            print("Deteniendo hand script...")
            try:
                hand_proc.terminate()
                hand_proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                print("hand script no respondió; matando proceso.")
                try:
                    hand_proc.kill()
                except Exception as e:
                    print("Error matando hand script:", e)
            except Exception as e:
                print("Error deteniendo hand script:", e)
            finally:
                hand_proc = None
        else:
            print("No hay hand script en ejecución.")


# -------------------- Procesar texto reconocido --------------------
def process_command_text(text):
    t = text.lower()
    print("[Reconocido]:", t)
    if any(w in t for w in ("play", "iniciar", "jugar", "arrancar")):
        launch_game()
    elif any(w in t for w in ("stop", "detener", "parar", "cerrar")):
        stop_game()
    elif any(w in t for w in ("exit", "quit", "salir del launcher", "salir")):
        speak("Hasta pronto. Gracias por jugar a Flappy Kids Hand Edition.")
        stop_game()
        # shutdown TTS y salir
        shutdown_tts()
        time.sleep(0.15)
        os._exit(0)
    else:
        print("Comando no reconocido (usa: play / stop / exit).")
        speak("No entendí el comando. Intenta otra vez.")


# -------------------- Guardar audio --------------------
def save_audio(audio, count):
    filename = os.path.join(AUDIO_SAVE_PATH, f"cmd_{count}.wav")
    try:
        with open(filename, "wb") as f:
            f.write(audio.get_wav_data())
        print(f"[AUDIO] guardado: {filename}")
    except Exception as e:
        print("Error guardando audio:", e)


# -------------------- Thread de reconocimiento --------------------
def recognizer_thread_loop(q):
    r = sr.Recognizer()
    try:
        mic = sr.Microphone(device_index=MIC_DEVICE_INDEX)
    except OSError as e:
        print("No se pudo abrir el micrófono:", e)
        speak("No se pudo acceder al micrófono. Cambie a modo texto o verifique el dispositivo.")
        return

    with mic as source:
        print("Ajustando al ruido ambiente (1s)...")
        r.adjust_for_ambient_noise(source, duration=1)
        print("Listo — comenzando escucha (di 'play' para iniciar).")

    audio_count = 0
    while True:
        with mic as source:
            print("Escuchando...")
            try:
                audio = r.listen(source, phrase_time_limit=PHRASE_TIME_LIMIT)
            except Exception as e:
                print("Error capturando audio:", e)
                time.sleep(0.2)
                continue

        audio_count += 1
       
        try:
            text = r.recognize_google(audio, language=LANG)
            q.put(text)
        except sr.UnknownValueError:
            print("No se entendió lo que dijiste.")
        except sr.RequestError as e:
            print("Error con el servicio de reconocimiento:", e)
            time.sleep(1)


# -------------------- Main loop --------------------
def main_loop():
    global game_proc, hand_proc
    # Encolar bienvenida (TTS thread debe estar ya corriendo)
    welcome_message()

    # iniciar thread de reconocimiento
    t = threading.Thread(target=recognizer_thread_loop, args=(cmd_q,), daemon=True)
    t.start()

    print("Launcher listo. Usa comandos de voz o escribe en consola.")
    print("Comandos: play / stop / exit")

    try:
        while True:
            try:
                cmd_text = cmd_q.get(timeout=0.2)
                process_command_text(cmd_text)
            except queue.Empty:
                time.sleep(0.2)

            # comprobar si alguno de los procesos terminó por su cuenta
            with proc_lock:
                if game_proc is not None and game_proc.poll() is not None:
                    print("El juego terminó (exit code):", game_proc.returncode)
                    game_proc = None
                if hand_proc is not None and hand_proc.poll() is not None:
                    print("El hand script terminó (exit code):", hand_proc.returncode)
                    hand_proc = None

    except KeyboardInterrupt:
        print("Launcher interrumpido por teclado. Cerrando...")
        stop_game()
        shutdown_tts()
        time.sleep(0.1)
        sys.exit(0)


if __name__ == "__main__":
    main_loop()
#submit github David rodriguez # ================= CONFIG  ============== #configuraciones 1.4
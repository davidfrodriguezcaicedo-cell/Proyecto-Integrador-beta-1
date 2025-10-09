import speech_recognition as sr
#codigo de prueba para ver si el micrófono funciona (no es parte del proyecto fue con ayuda de ia para probar el micrófono y ver si funciona)
DEVICE_INDEX = 3    
LANG = "es-ES"

r = sr.Recognizer()
try:
    with sr.Microphone(device_index=DEVICE_INDEX) as source:
        print("Ajustando al ruido ambiente (2s)...")
        r.adjust_for_ambient_noise(source, duration=2)
        print("Habla ahora (grabando hasta 5s)...")
        audio = r.listen(source, phrase_time_limit=5)
except OSError as e:
    print("ERROR: No se pudo abrir el micrófono en el índice", DEVICE_INDEX, ":", e)
    raise SystemExit

# guardar en wav para verificar
wav_data = audio.get_wav_data()
with open("last.wav", "wb") as f:
    f.write(wav_data)

print("Archivo guardado: last.wav  — ábrelo y reproduce para verificar qué se grabó.")
# ================================================================
# 📡 Servidor TCP para Teltonika FMC150 (Codec8 / Codec8E)
# Autor: ChatGPT
# ================================================================
import socket
import struct
from datetime import datetime

# =========================
# 🔧 CONFIGURACIÓN
# =========================
HOST = '0.0.0.0'   # Escucha en todas las interfaces
PORT = 5020        # Puerto local (cámbialo si lo usas en ngrok)
BUFFER_SIZE = 4096

# Diccionario de IO IDs de interés
IO_MAP = {
    239: "Ignition",
    240: "Movement",
    24: "Speed",
    387: "GPS Location",
    21: "GSM Signal",
    36: "RPM (A)",
    85: "RPM (B)",
    32: "Engine Temp (A)",
    115: "Engine Temp (B)",
    31: "Engine Load",
    1159: "Oil Level",
    48: "Fuel Level (A)",
    89: "Fuel Level (B)",
    12: "Fuel Used (GPS)",
    60: "Instant Fuel",
    281: "OBD Faults",
    16: "Odometer (A)",
    87: "Odometer (B)",
    199: "Trip Odometer",
    253: "Event Type",
    254: "Event G-Value"
}

# =========================
# 🧠 FUNCIONES AUXILIARES
# =========================
def recv_exact(conn, length):
    data = b''
    while len(data) < length:
        part = conn.recv(length - len(data))
        if not part:
            raise ConnectionError("Conexión cerrada inesperadamente")
        data += part
    return data

def bytes_to_int(b):
    return int.from_bytes(b, byteorder='big', signed=False)

def parse_codec8e_record(data):
    """
    Decodifica un solo registro Codec8E o Codec8
    """
    record = {}
    try:
        # Timestamp (8 bytes)
        ts = bytes_to_int(data[0:8])
        record['timestamp'] = datetime.utcfromtimestamp(ts/1000).strftime('%Y-%m-%d %H:%M:%S')

        # Priority
        record['priority'] = data[8]

        # GPS Data
        lon = struct.unpack('>i', data[9:13])[0] / 10000000
        lat = struct.unpack('>i', data[13:17])[0] / 10000000
        alt = struct.unpack('>H', data[17:19])[0]
        ang = struct.unpack('>H', data[19:21])[0]
        sat = data[21]
        spd = struct.unpack('>H', data[22:24])[0]

        record.update({
            "longitude": lon,
            "latitude": lat,
            "altitude": alt,
            "angle": ang,
            "satellites": sat,
            "speed_kmh": spd
        })

        # IO Elements
        io_start = 24
        total_io = data[io_start]
        pos = io_start + 1

        for io_size in [1, 2, 4, 8]:
            count = data[pos]
            pos += 1
            for _ in range(count):
                io_id = data[pos]
                pos += 1
                io_value = int.from_bytes(data[pos:pos + io_size], byteorder='big', signed=False)
                pos += io_size
                if io_id in IO_MAP:
                    record[IO_MAP[io_id]] = io_value

        return record, pos
    except Exception as e:
        print(f"[!] Error parseando record: {e}")
        return {}, len(data)

# =========================
# ⚡ SERVIDOR PRINCIPAL
# =========================
def handle_client(conn, addr):
    print(f"\n📲 Nueva conexión desde {addr}")

    # Leer IMEI
    imei_len_bytes = conn.recv(2)
    if not imei_len_bytes:
        print("❌ No se recibió IMEI length.")
        return
    imei_len = imei_len_bytes[0]
    imei = conn.recv(imei_len).decode('utf-8', errors='ignore')
    print(f"✅ IMEI recibido: {imei}")
    conn.sendall(b'\x01')  # ACK de IMEI

    # Recibir cabecera
    header = recv_exact(conn, 8)
    preamble = header[:4]
    data_length = struct.unpack('>I', header[4:])[0]
    payload = recv_exact(conn, data_length)

    codec_id = payload[0]
    num_records = payload[1]
    print(f"📦 Codec: {codec_id}, Registros: {num_records}")

    pos = 2
    all_records = []
    for _ in range(num_records):
        record_data = payload[pos:]
        record, consumed = parse_codec8e_record(record_data)
        record["IMEI"] = imei
        all_records.append(record)
        pos += consumed

    # Leer CRC (últimos 4 bytes)
    crc_recv = recv_exact(conn, 4)

    # ACK al dispositivo
    conn.sendall(struct.pack('>I', num_records))
    print("✅ ACK de datos enviado")

    # Mostrar registros
    for r in all_records:
        print("\n--- Registro recibido ---")
        for k, v in r.items():
            print(f"{k}: {v}")
        print("--------------------------")

def start_server():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind((HOST, PORT))
    s.listen(5)
    print(f"🚀 Servidor escuchando en {HOST}:{PORT}")
    try:
        while True:
            conn, addr = s.accept()
            handle_client(conn, addr)
            conn.close()
    except KeyboardInterrupt:
        print("\n🛑 Servidor detenido")
    finally:
        s.close()

if __name__ == "__main__":
    start_server()

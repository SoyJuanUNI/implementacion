import socket
import struct
import datetime
import csv

HOST = '0.0.0.0'
PORT = 5055

# ============================
# 🔹 Cargar nombres desde CSV
# ============================
def cargar_io_desde_csv(ruta_csv):
    io_dict = {}
    try:
        with open(ruta_csv, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f, delimiter=';')
            for fila in reader:
                id_texto = fila['Parámetro (ID)']
                # Puede venir como "36 ó 85", tomamos ambos
                for parte in id_texto.replace('ó', 'o').split('o'):
                    parte = parte.strip()
                    if parte.isdigit():
                        io_dict[int(parte)] = fila['Nombre del Dato']
        print(f"✅ IO IDs cargados desde {ruta_csv}: {len(io_dict)} registros")
    except Exception as e:
        print(f"⚠ Error cargando CSV: {e}")
    return io_dict

IO_NAMES = cargar_io_desde_csv("data.csv")

# ============================
# 🔹 Decodificación AVL
# ============================
def decode_avl_data(data):
    try:
        idx = 8  # saltar preámbulo
        codec_id = data[idx]
        idx += 1
        num_records = data[idx]
        idx += 1
        print(f"📦 Codec: {codec_id}, Registros: {num_records}")

        for record_num in range(num_records):
            print(f"\n📍 Registro {record_num+1}/{num_records}")
            timestamp = struct.unpack(">Q", data[idx:idx+8])[0]
            idx += 8
            date = datetime.datetime.utcfromtimestamp(timestamp/1000)
            priority = data[idx]; idx += 1

            lon = struct.unpack(">i", data[idx:idx+4])[0] / 10000000
            lat = struct.unpack(">i", data[idx+4:idx+8])[0] / 10000000
            alt = struct.unpack(">h", data[idx+8:idx+10])[0]
            angle = struct.unpack(">H", data[idx+10:idx+12])[0]
            satellites = data[idx+12]
            speed = struct.unpack(">H", data[idx+13:idx+15])[0]
            idx += 15

            print(f"  🕒 {date} | 🌍 {lat:.6f}, {lon:.6f} | 🚗 {speed} km/h | 🛰 {satellites}")

            event_io = data[idx]; idx += 1
            total_io = data[idx]; idx += 1
            print(f"  📊 Event IO ID: {event_io}, Total IOs: {total_io}")

            io_data = {}

            # Procesar grupos (1B, 2B, 4B, 8B)
            for size in [1, 2, 4, 8]:
                if idx >= len(data): break
                count = data[idx]; idx += 1
                for _ in range(count):
                    io_id = data[idx]; idx += 1
                    value = int.from_bytes(data[idx:idx+size], 'big'); idx += size
                    io_data[io_id] = value

            if io_data:
                print("  ⚙ IO Elements:")
                for io_id, val in io_data.items():
                    nombre = IO_NAMES.get(io_id, None)
                    if nombre:
                        print(f"     IO_{io_id} ({nombre}): {val}")
                    else:
                        print(f"     IO_{io_id}: {val}")
        print("\n✅ Decodificación completa")

    except Exception as e:
        print(f"❌ Error decodificando AVL: {e}")

# ============================
# 🔹 Servidor TCP
# ============================
def start_server():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, PORT))
        s.listen(5)
        print(f"📡 Servidor escuchando en {HOST}:{PORT}")

        while True:
            conn, addr = s.accept()
            print(f"🚗 Nueva conexión desde {addr}")
            with conn:
                while True:
                    data = conn.recv(4096)
                    if not data:
                        print("🔌 Conexión cerrada")
                        break

                    if len(data) < 20:
                        try:
                            imei_len = struct.unpack(">H", data[:2])[0]
                            imei = data[2:2+imei_len].decode()
                            print(f"📱 IMEI: {imei}")
                            conn.sendall(b'\x01')
                        except:
                            print("⚠ Error leyendo IMEI")
                        continue

                    print(f"📦 Paquete AVL recibido ({len(data)} bytes)")
                    decode_avl_data(data)

                    # ACK con número de registros
                    if len(data) > 17:
                        num_records = data[17]
                        conn.sendall(struct.pack(">I", num_records))
                    else:
                        conn.sendall(b'\x00\x00\x00\x01')

if __name__ == "__main__":
    start_server()

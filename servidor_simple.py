import socket
import struct
import datetime

HOST = '0.0.0.0'
PORT = 5055

def decode_simple_avl(data):
    """Decodifica solo los datos GPS básicos de Teltonika."""
    try:
        if len(data) < 16:
            print(f"❌ Paquete muy corto: {len(data)} bytes")
            return
            
        idx = 8  # salta preámbulo
        codec_id = data[idx]
        idx += 1
        num_records = data[idx]
        idx += 1

        print(f"📦 Codec ID: {codec_id}, Registros: {num_records}")

        valid_records = 0
        
        for record_num in range(num_records):
            try:
                if idx + 24 > len(data):  # Mínimo para timestamp + priority + GPS
                    break
                    
                # Timestamp (8 bytes)
                timestamp = struct.unpack(">Q", data[idx:idx+8])[0]
                idx += 8
                
                # Priority (1 byte)
                priority = data[idx]
                idx += 1

                # GPS Element (15 bytes)
                lon = struct.unpack(">i", data[idx:idx+4])[0] / 10000000.0
                lat = struct.unpack(">i", data[idx+4:idx+8])[0] / 10000000.0
                alt = struct.unpack(">h", data[idx+8:idx+10])[0]
                angle = struct.unpack(">H", data[idx+10:idx+12])[0]
                satellites = data[idx+12]
                speed = struct.unpack(">H", data[idx+13:idx+15])[0]
                idx += 15

                # Validar datos GPS
                if (abs(lat) <= 90 and abs(lon) <= 180 and 
                    speed < 500 and satellites < 50 and
                    timestamp > 1000000000000 and timestamp < 2000000000000):
                    
                    date = datetime.datetime.utcfromtimestamp(timestamp / 1000)
                    valid_records += 1
                    
                    print(f"\n✅ UBICACIÓN VÁLIDA #{valid_records}:")
                    print(f"   🕐 Fecha/Hora UTC: {date}")
                    print(f"   🌍 Latitud: {lat:.7f}, Longitud: {lon:.7f}")
                    print(f"   🚗 Velocidad: {speed} km/h, Altitud: {alt} m")
                    print(f"   🛰 Satélites: {satellites}, Ángulo: {angle}°")
                    print(f"   📍 Google Maps: https://maps.google.com/?q={lat},{lon}")
                else:
                    print(f"   ⚠ Registro {record_num+1}: Datos GPS inválidos")
                
                # Saltar el resto del registro (IO elements)
                # Para codec 8 extended, esto es más complejo, pero saltamos por ahora
                if codec_id == 142:  # 8E extended
                    # Saltar hasta el próximo registro o final
                    remaining = len(data) - idx
                    if remaining > 200:  # Si hay mucho restante, saltamos un chunk
                        idx += min(100, remaining // (num_records - record_num))
                else:
                    # Para codec 8 normal, intentamos saltar IOs básicos
                    if idx + 2 < len(data):
                        total_io = data[idx + 1]  # Después del event_io_id
                        idx += 2 + min(total_io * 3, 100)  # Estimación conservadora
                        
            except Exception as e:
                print(f"   ❌ Error en registro {record_num+1}: {e}")
                break

        print(f"\n📊 RESUMEN: {valid_records} ubicaciones válidas de {num_records} registros")

    except Exception as e:
        print(f"❌ Error general: {e}")

def start_server():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, PORT))
        s.listen(5)
        print(f"📡 Servidor GPS Simple escuchando en {HOST}:{PORT}")
        print("🎯 Solo mostrará ubicaciones válidas\n")

        while True:
            try:
                conn, addr = s.accept()
                print(f"🚗 Nueva conexión desde {addr}")
                
                with conn:
                    while True:
                        try:
                            data = conn.recv(4096)
                            if not data:
                                print("🔌 Conexión cerrada")
                                break

                            # Si es IMEI
                            if len(data) < 20:
                                try:
                                    imei_length = struct.unpack(">H", data[:2])[0]
                                    imei = data[2:2+imei_length].decode("ascii")
                                    print(f"📱 IMEI: {imei}")
                                    conn.sendall(b'\x01')
                                    continue
                                except:
                                    continue

                            # Si es paquete AVL
                            print(f"\n📦 Procesando {len(data)} bytes de datos GPS...")
                            decode_simple_avl(data)
                            
                            # Enviar ACK
                            try:
                                if len(data) > 17:
                                    num_records = data[17]
                                    ack = struct.pack(">I", num_records)
                                else:
                                    ack = b'\x00\x00\x00\x01'
                                conn.sendall(ack)
                                print("✅ ACK enviado\n" + "="*60)
                            except:
                                conn.sendall(b'\x00\x00\x00\x01')
                                
                        except Exception as e:
                            print(f"❌ Error en recepción: {e}")
                            break
                            
            except Exception as e:
                print(f"❌ Error en conexión: {e}")
                continue

if __name__ == "__main__":
    start_server()
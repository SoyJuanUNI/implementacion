#!/usr/bin/env python3
"""
Demo Telemetría - Generador de datos de prueba
Genera datos de telemetría completos para probar el analizador
"""

import datetime
import json
from datetime import timezone, timedelta

def create_demo_telemetry():
    """Crea datos de telemetría de demostración para probar el analizador."""
    
    # Zona horaria de Colombia
    COLOMBIA_TZ = timezone(timedelta(hours=-5))
    
    # Datos de demostración más completos para mostrar todas las funcionalidades
    demo_data = {
        "device_imei": "357805041226043",
        "timestamp": datetime.datetime.now(COLOMBIA_TZ).strftime("%Y%m%d_%H%M%S"),
        "total_records": 1,
        "records": [
            {
                "timestamp": 1729123456789,
                "datetime": datetime.datetime.now(COLOMBIA_TZ).isoformat(),
                "priority": 1,
                "latitude": 2.9580066,
                "longitude": -75.2979116,
                "altitude": 459,
                "angle": 45,
                "satellites": 12,
                "speed": 65,
                "telemetry": {
                    # Estados del vehículo
                    "239": {
                        "value": 1,
                        "parameter": {
                            "name": "Estado_Ignicion",
                            "description": "Estado del motor",
                            "unit": "",
                            "type": "digital"
                        },
                        "raw_value": 1
                    },
                    "240": {
                        "value": 1,
                        "parameter": {
                            "name": "Estado_Movimiento",
                            "description": "Detección de movimiento",
                            "unit": "",
                            "type": "digital"
                        },
                        "raw_value": 1
                    },
                    # Conectividad
                    "21": {
                        "value": 4,
                        "parameter": {
                            "name": "GSM_Signal",
                            "description": "Intensidad señal red",
                            "unit": "",
                            "type": "analog"
                        },
                        "raw_value": 4
                    },
                    # Motor y rendimiento
                    "36": {
                        "value": 2850,
                        "parameter": {
                            "name": "RPM_Motor_36",
                            "description": "Revoluciones motor",
                            "unit": "RPM",
                            "type": "analog"
                        },
                        "raw_value": 2850
                    },
                    "32": {
                        "value": 89,
                        "parameter": {
                            "name": "Temperatura_Motor_32",
                            "description": "Temp refrigerante",
                            "unit": "°C",
                            "type": "analog"
                        },
                        "raw_value": 89
                    },
                    "31": {
                        "value": 65,
                        "parameter": {
                            "name": "Carga_Motor",
                            "description": "Carga del motor",
                            "unit": "%",
                            "type": "analog"
                        },
                        "raw_value": 65
                    },
                    # Combustible
                    "48": {
                        "value": 78,
                        "parameter": {
                            "name": "Nivel_Combustible_48",
                            "description": "Combustible tanque",
                            "unit": "%",
                            "type": "analog"
                        },
                        "raw_value": 78
                    },
                    "60": {
                        "value": 12.5,
                        "parameter": {
                            "name": "Consumo_Instantaneo",
                            "description": "Consumo por hora",
                            "unit": "L/h",
                            "type": "analog"
                        },
                        "raw_value": 125
                    },
                    # Diagnóstico
                    "16": {
                        "value": 145678.5,
                        "parameter": {
                            "name": "Odometro_Total_16",
                            "description": "Distancia total",
                            "unit": "km",
                            "type": "odometer"
                        },
                        "raw_value": 145678500
                    },
                    "199": {
                        "value": 234.7,
                        "parameter": {
                            "name": "Odometro_Viaje",
                            "description": "Distancia viaje",
                            "unit": "km",
                            "type": "odometer"
                        },
                        "raw_value": 234700
                    },
                    "281": {
                        "value": "Sin fallas",
                        "parameter": {
                            "name": "Fallas_OBD",
                            "description": "Códigos de falla",
                            "unit": "",
                            "type": "diagnostic"
                        },
                        "raw_value": 0
                    }
                }
            }
        ]
    }
    
    # Guardar archivo de demostración
    filename = f"telemetria_{demo_data['device_imei']}_{demo_data['timestamp']}.json"
    
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(demo_data, f, indent=2, ensure_ascii=False)
    
    print(f"✅ Archivo de telemetría demo creado: {filename}")
    print("📊 Datos de demostración incluidos:")
    print("   🔥 Estado de ignición: ENCENDIDO")
    print("   🚗 Estado de movimiento: EN MOVIMIENTO")
    print("   📶 Señal GSM: EXCELENTE (4/5)")
    print("   ⚡ RPM: 2,850 (NORMAL)")
    print("   🌡️ Temperatura motor: 89°C (NORMAL)")
    print("   💪 Carga del motor: 65% (MEDIA)")
    print("   ⛽ Combustible: 78% (OK)")
    print("   🛣️ Odómetro total: 145,678.5 km")
    print("   🛣️ Odómetro viaje: 234.7 km")
    print("   ✅ Diagnóstico OBD: SIN FALLAS")
    print("   📍 Ubicación GPS: Neiva, Colombia")
    
    return filename

if __name__ == "__main__":
    print("🔧 GENERADOR DE TELEMETRÍA DEMO")
    print("=" * 50)
    demo_file = create_demo_telemetry()
    print(f"\n🎯 Archivo listo: {demo_file}")
    print("📝 Para analizar ejecuta: python analizador_telemetria.py")
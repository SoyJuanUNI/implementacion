#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import csv

def actualizar_imei_csv(nuevo_imei):
    """Actualiza el IMEI en todos los registros del CSV"""
    
    archivo_csv = "rastreo_gps_completo.csv"
    
    print(f"🔄 Actualizando IMEI en CSV a: {nuevo_imei}")
    
    try:
        # Leer todas las líneas
        with open(archivo_csv, 'r', encoding='utf-8') as file:
            lines = file.readlines()
        
        # Procesar líneas
        nueva_data = []
        header = lines[0].strip()
        nueva_data.append(header)
        
        registros_actualizados = 0
        
        for line in lines[1:]:
            if line.strip():
                campos = line.strip().split(',')
                if len(campos) >= 2:
                    # Actualizar el IMEI (campo 2)
                    campos[1] = nuevo_imei
                    nueva_linea = ','.join(campos)
                    nueva_data.append(nueva_linea)
                    registros_actualizados += 1
        
        # Escribir archivo actualizado
        with open(archivo_csv, 'w', encoding='utf-8', newline='') as file:
            for line in nueva_data:
                file.write(line + '\n')
        
        print(f"✅ {registros_actualizados} registros actualizados con IMEI: {nuevo_imei}")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    # Ejemplo de uso - reemplaza con el IMEI real
    imei_real = input("Ingresa el IMEI real del dispositivo: ")
    if imei_real:
        actualizar_imei_csv(imei_real)
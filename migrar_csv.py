#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import csv
import pandas as pd

def migrar_csv():
    """Migra el CSV antiguo al nuevo formato con IMEI"""
    
    archivo_origen = "rastreo_gps_completo.csv"
    archivo_destino = "rastreo_gps_completo_backup.csv"
    archivo_nuevo = "rastreo_gps_completo.csv"
    
    print("🔄 Migrando CSV al nuevo formato con columna IMEI...")
    
    try:
        # Hacer backup del archivo original
        import shutil
        shutil.copy(archivo_origen, archivo_destino)
        print(f"✅ Backup creado: {archivo_destino}")
        
        # Leer CSV con manejo flexible de errores
        with open(archivo_origen, 'r', encoding='utf-8') as file:
            reader = csv.reader(file)
            headers_originales = next(reader)
            print(f"Headers originales: {headers_originales}")
            
            filas_originales = []
            for fila in reader:
                # Limpiar la fila para manejar problemas de formato
                if len(fila) > len(headers_originales):
                    fila = fila[:len(headers_originales)]
                elif len(fila) < len(headers_originales):
                    fila.extend([''] * (len(headers_originales) - len(fila)))
                filas_originales.append(fila)
        
        print(f"📊 Leídas {len(filas_originales)} filas de datos")
        
        # Crear nuevos headers con IMEI como segunda columna
        nuevos_headers = ['Fecha_Hora_COL', 'IMEI'] + headers_originales[1:]
        print(f"Nuevos headers: {nuevos_headers}")
        
        # Escribir el nuevo archivo CSV
        with open(archivo_nuevo, 'w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(nuevos_headers)
            
            for fila in filas_originales:
                # Insertar IMEI por defecto para datos existentes
                nueva_fila = [fila[0], '357805041226043'] + fila[1:]
                writer.writerow(nueva_fila)
        
        print(f"✅ Archivo migrado exitosamente: {archivo_nuevo}")
        print(f"📋 {len(filas_originales)} registros migrados con IMEI por defecto")
        
    except Exception as e:
        print(f"❌ Error en migración: {e}")

if __name__ == "__main__":
    migrar_csv()
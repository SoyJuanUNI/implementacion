import pandas as pd

def debug_csv():
    archivo_csv = "rastreo_gps_completo.csv"
    
    print("=== DIAGNÓSTICO DEL CSV ===")
    
    # Intentar leer el CSV de diferentes maneras
    try:
        print("1. Leyendo con pandas normal...")
        df = pd.read_csv(archivo_csv)
        print(f"   ✅ Filas leídas: {len(df)}")
        print(f"   ✅ Columnas: {list(df.columns)}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
        
        print("\n2. Intentando con on_bad_lines='skip'...")
        try:
            df = pd.read_csv(archivo_csv, on_bad_lines='skip')
            print(f"   ✅ Filas leídas: {len(df)}")
            print(f"   ✅ Columnas: {list(df.columns)}")
        except Exception as e2:
            print(f"   ❌ Error: {e2}")
            return
    
    print(f"\n3. Analizando datos...")
    print(f"   Total de filas: {len(df)}")
    
    # Verificar coordenadas válidas
    validas = df[(df['Latitud'] != 0.0) & (df['Longitud'] != 0.0) & 
                 (df['Latitud'].notna()) & (df['Longitud'].notna())]
    
    print(f"   Filas con coordenadas válidas: {len(validas)}")
    
    # Mostrar algunas filas para ver qué pasa
    print(f"\n4. Primeras 5 filas del CSV:")
    print(df.head())
    
    print(f"\n5. Filas con coordenadas válidas:")
    if len(validas) > 0:
        print(validas[['Fecha_Hora_COL', 'Latitud', 'Longitud', 'Velocidad_kmh']].head(10))
    else:
        print("   ❌ No hay coordenadas válidas!")
        
    print(f"\n6. Estadísticas de coordenadas:")
    print(f"   Latitud - Min: {df['Latitud'].min()}, Max: {df['Latitud'].max()}")
    print(f"   Longitud - Min: {df['Longitud'].min()}, Max: {df['Longitud'].max()}")
    
    # Ver cuántas filas tienen coordenadas 0,0
    ceros = df[(df['Latitud'] == 0.0) & (df['Longitud'] == 0.0)]
    print(f"   Filas con coordenadas 0,0: {len(ceros)}")

if __name__ == "__main__":
    debug_csv()
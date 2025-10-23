import pandas as pd
import folium
from folium import plugins
import webbrowser
import os

def main():
    """Función principal para crear el mapa de recorrido GPS"""
    archivo_csv = "rastreo_gps_completo.csv"
    archivo_mapa = "mapa_recorrido_gps.html"
    
    print("=== VISUALIZADOR DE RECORRIDO GPS ===")
    print(f"Procesando archivo: {archivo_csv}")
    
    try:
        # Leer el archivo CSV con manejo de errores de formato
        print("Intentando leer archivo CSV...")
        try:
            df = pd.read_csv(archivo_csv, encoding='utf-8', on_bad_lines='skip')
        except UnicodeDecodeError:
            try:
                df = pd.read_csv(archivo_csv, encoding='latin-1', on_bad_lines='skip')
            except:
                df = pd.read_csv(archivo_csv, encoding='cp1252', on_bad_lines='skip')
        except Exception as e:
            print(f"Error al leer CSV: {e}")
            # Último intento: usar pandas con configuración más permisiva
            df = pd.read_csv(archivo_csv, encoding='utf-8', sep=',', 
                           quotechar='"', skipinitialspace=True, 
                           on_bad_lines='skip', engine='python')
        
        print(f"Archivo CSV leído exitosamente. Total de filas: {len(df)}")
        
        # Filtrar datos válidos (sin coordenadas 0,0 y con valores reales)
        df_valido = df[(df['Latitud'] != 0.0) & (df['Longitud'] != 0.0) & 
                      (df['Latitud'].notna()) & (df['Longitud'].notna())].copy()
        
        if df_valido.empty:
            print("❌ No se encontraron coordenadas válidas en el archivo")
            return
            
        print(f"✅ Se encontraron {len(df_valido)} puntos válidos de GPS")
        
        # Ordenar por fecha y hora
        df_valido['Fecha_Hora_COL'] = pd.to_datetime(df_valido['Fecha_Hora_COL'])
        df_valido = df_valido.sort_values('Fecha_Hora_COL').reset_index(drop=True)
        
        # Calcular el centro del mapa
        lat_centro = df_valido['Latitud'].mean()
        lon_centro = df_valido['Longitud'].mean()
        
        print(f"Centro del mapa: {lat_centro:.6f}, {lon_centro:.6f}")
        
        # Crear el mapa base centrado en la ubicación
        mapa = folium.Map(
            location=[lat_centro, lon_centro],
            zoom_start=16,
            tiles='OpenStreetMap'
        )
        
        # Preparar las coordenadas para la línea de recorrido
        coordenadas_recorrido = []
        
        print(f"Añadiendo {len(df_valido)} puntos al mapa...")
        
        # Añadir TODOS los marcadores numerados
        puntos_añadidos = 0
        for i, row in df_valido.iterrows():
            lat, lon = row['Latitud'], row['Longitud']
            coordenadas_recorrido.append([lat, lon])
            puntos_añadidos += 1
            
            # Crear contenido del popup
            fecha_formateada = row['Fecha_Hora_COL'].strftime('%d/%m/%Y %H:%M:%S')
            
            popup_content = f"""
            <div style="width: 280px; font-family: Arial;">
                <h4 style="margin: 0; color: #2E86AB;">📍 Punto {puntos_añadidos} de {len(df_valido)}</h4>
                <hr style="margin: 5px 0;">
                <b>🕒 Fecha/Hora:</b> {fecha_formateada}<br>
                <b>📍 Coordenadas:</b> {lat:.6f}, {lon:.6f}<br>
                <b>🚗 Velocidad:</b> {row['Velocidad_kmh']} km/h<br>
                <b>⛰️ Altitud:</b> {row['Altitud_m']} m<br>
                <b>📶 Satélites:</b> {row['Satelites']}<br>
                <b>🛣️ Odómetro:</b> {row['Odometro_km']} km<br>
                <b>⛽ Combustible:</b> {row['Combustible_pct']}%<br>
                <hr style="margin: 5px 0;">
                <a href="https://maps.google.com/?q={lat},{lon}" target="_blank" 
                   style="color: #2E86AB; text-decoration: none;">
                   🗺️ Ver en Google Maps
                </a>
            </div>
            """
            
            # Determinar el color del marcador según la velocidad
            if row['Velocidad_kmh'] == 0:
                color = 'red'
                icono = 'stop'
            elif row['Velocidad_kmh'] < 15:
                color = 'orange'
                icono = 'play'
            else:
                color = 'green'
                icono = 'fast-forward'
            
            # Crear un marcador más visible y distinguible
            # Círculo principal más grande
            folium.CircleMarker(
                location=[lat, lon],
                radius=15,
                popup=folium.Popup(popup_content, max_width=320),
                tooltip=f"Punto {puntos_añadidos}: {fecha_formateada} - {row['Velocidad_kmh']} km/h",
                color='black',
                weight=3,
                fillColor=color,
                fillOpacity=0.8
            ).add_to(mapa)
            
            # Círculo interno con el número
            folium.CircleMarker(
                location=[lat, lon],
                radius=10,
                color='white',
                weight=1,
                fillColor='white',
                fillOpacity=1.0
            ).add_to(mapa)
            
            # Número del punto bien visible
            folium.Marker(
                location=[lat, lon],
                icon=folium.DivIcon(
                    html=f'<div style="font-size: 12px; color: black; font-weight: bold; text-align: center; line-height: 20px; font-family: Arial;">{puntos_añadidos}</div>',
                    icon_size=(20, 20),
                    icon_anchor=(10, 10)
                )
            ).add_to(mapa)
            
            # Mostrar progreso cada 10 puntos
            if puntos_añadidos % 10 == 0:
                print(f"  ✅ Procesados {puntos_añadidos}/{len(df_valido)} puntos...")
        
        print(f"✅ Total de puntos añadidos al mapa: {puntos_añadidos}")
        
        # Añadir línea de recorrido conectando todos los puntos
        if len(coordenadas_recorrido) > 1:
            print("Creando línea de recorrido...")
            
            # Línea principal del recorrido
            folium.PolyLine(
                locations=coordenadas_recorrido,
                color='#2E86AB',
                weight=4,
                opacity=0.8,
                popup='🛣️ Recorrido GPS - Línea de trayectoria'
            ).add_to(mapa)
            
            # Línea animada para mostrar la dirección
            try:
                plugins.AntPath(
                    locations=coordenadas_recorrido,
                    color='#FF6B6B',
                    weight=3,
                    opacity=0.7,
                    delay=800,
                    dash_array=[10, 20],
                    pulse_color='#FF6B6B'
                ).add_to(mapa)
            except:
                print("⚠️ No se pudo añadir la animación de recorrido")
        
        # Marcadores especiales para inicio y fin
        if len(coordenadas_recorrido) > 0:
            # Marcador de INICIO
            folium.Marker(
                location=coordenadas_recorrido[0],
                popup=f"""
                <div style="text-align: center;">
                    <h3 style="color: #4CAF50;">🚩 INICIO</h3>
                    <b>Primer punto del recorrido</b><br>
                    {df_valido.iloc[0]['Fecha_Hora_COL'].strftime('%d/%m/%Y %H:%M:%S')}
                </div>
                """,
                tooltip="🚩 Punto de INICIO del recorrido",
                icon=folium.Icon(color='blue', icon='play', prefix='fa')
            ).add_to(mapa)
            
            # Marcador de FIN (solo si hay más de un punto)
            if len(coordenadas_recorrido) > 1:
                folium.Marker(
                    location=coordenadas_recorrido[-1],
                    popup=f"""
                    <div style="text-align: center;">
                        <h3 style="color: #F44336;">🏁 FIN</h3>
                        <b>Último punto del recorrido</b><br>
                        {df_valido.iloc[-1]['Fecha_Hora_COL'].strftime('%d/%m/%Y %H:%M:%S')}
                    </div>
                    """,
                    tooltip="🏁 Punto FINAL del recorrido",
                    icon=folium.Icon(color='purple', icon='stop', prefix='fa')
                ).add_to(mapa)
        
        # Panel de información del recorrido
        inicio = df_valido.iloc[0]['Fecha_Hora_COL']
        fin = df_valido.iloc[-1]['Fecha_Hora_COL']
        duracion = fin - inicio
        
        info_html = f"""
        <div style="position: fixed; 
                    top: 10px; right: 10px; width: 300px; 
                    background-color: white; border: 2px solid #2E86AB; 
                    border-radius: 10px; z-index:9999; 
                    font-size: 13px; padding: 15px; box-shadow: 0 4px 8px rgba(0,0,0,0.1);">
        
        <h3 style="margin: 0 0 10px 0; color: #2E86AB; text-align: center;">
            📊 Resumen del Recorrido
        </h3>
        
        <b>📍 TOTAL de puntos GPS:</b> {len(df_valido)}<br>
        <b>📊 Puntos mostrados en mapa:</b> {puntos_añadidos}<br>
        <b>🕒 Inicio:</b> {inicio.strftime('%d/%m/%Y %H:%M')}<br>
        <b>🕒 Fin:</b> {fin.strftime('%d/%m/%Y %H:%M')}<br>
        <b>⏱️ Duración:</b> {str(duracion).split('.')[0]}<br>
        <b>🚗 Velocidad máx:</b> {df_valido['Velocidad_kmh'].max():.0f} km/h<br>
        <b>🛣️ Odómetro final:</b> {df_valido['Odometro_km'].iloc[-1]:.1f} km<br>
        
        <hr style="margin: 10px 0;">
        <b>🎨 Leyenda de colores:</b><br>
        <span style="color: blue;">🔵</span> Inicio | 
        <span style="color: purple;">🟣</span> Fin<br>
        <span style="color: red;">🔴</span> Detenido (0 km/h) | 
        <span style="color: orange;">🟠</span> Lento (&lt;15 km/h) | 
        <span style="color: green;">🟢</span> Rápido (≥15 km/h)
        
        <hr style="margin: 10px 0;">
        <small><b>💡 Tip:</b> Haz clic en los círculos numerados<br>para ver información detallada de cada punto</small>
        
        </div>
        """
        
        mapa.get_root().html.add_child(folium.Element(info_html))
        
        # Añadir controles adicionales
        folium.LayerControl().add_to(mapa)
        
        # Medidor de distancia
        try:
            plugins.MeasureControl(primary_length_unit='kilometers').add_to(mapa)
        except:
            pass
        
        # Guardar el mapa
        mapa.save(archivo_mapa)
        print(f"✅ Mapa guardado como: {archivo_mapa}")
        
        # Abrir automáticamente en el navegador
        try:
            ruta_completa = os.path.abspath(archivo_mapa)
            webbrowser.open(f'file:///{ruta_completa}')
            print("🌐 Abriendo mapa en el navegador...")
        except Exception as e:
            print(f"⚠️ No se pudo abrir automáticamente: {e}")
            print(f"📁 Abre manualmente el archivo: {archivo_mapa}")
        
        print("\n🎉 ¡Mapa creado exitosamente!")
        print(f"� Estadísticas del recorrido:")
        print(f"   • Total de registros en CSV: {len(df)}")
        print(f"   • Puntos válidos (con GPS): {len(df_valido)}")
        print(f"   • Puntos añadidos al mapa: {puntos_añadidos}")
        print(f"   • Duración del recorrido: {str(duracion).split('.')[0]}")
        print(f"   • Velocidad máxima: {df_valido['Velocidad_kmh'].max():.0f} km/h")
        print("\n�💡 En el mapa puedes:")
        print("   - Hacer clic en los CÍRCULOS NUMERADOS para ver información detallada")
        print("   - Ver la línea azul que conecta todo el recorrido en orden")
        print("   - Seguir la línea roja animada que muestra la dirección")
        print("   - Usar las herramientas de medición y zoom")
        print("   - Los números en los círculos van del 1 al", puntos_añadidos)
        
    except Exception as e:
        print(f"❌ Error al procesar el archivo: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
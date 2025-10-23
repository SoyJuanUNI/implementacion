import pandas as pd
import folium
from folium import plugins
import webbrowser
import os
from datetime import datetime

def crear_mapa_recorrido(archivo_csv):
    """
    Crea un mapa interactivo con el recorrido GPS desde el archivo CSV
    """
    try:
        # Leer el archivo CSV
        print("Leyendo archivo CSV...")
        df = pd.read_csv(archivo_csv, encoding='utf-8')
        
        # Filtrar datos válidos (sin coordenadas 0,0)
        df_valido = df[(df['Latitud'] != 0.0) & (df['Longitud'] != 0.0)].copy()
        
        if df_valido.empty:
            print("No se encontraron coordenadas válidas en el archivo")
            return None
            
        print(f"Se encontraron {len(df_valido)} puntos válidos de GPS")
        
        # Ordenar por fecha y hora
        df_valido['Fecha_Hora_COL'] = pd.to_datetime(df_valido['Fecha_Hora_COL'])
        df_valido = df_valido.sort_values('Fecha_Hora_COL')
        
        # Calcular el centro del mapa
        lat_centro = df_valido['Latitud'].mean()
        lon_centro = df_valido['Longitud'].mean()
        
        # Crear el mapa base
        mapa = folium.Map(
            location=[lat_centro, lon_centro],
            zoom_start=15,
            tiles='OpenStreetMap'
        )
        
        # Preparar las coordenadas para la línea de recorrido
        coordenadas_recorrido = []
        
        # Añadir marcadores numerados y recopilar coordenadas
        for i, (idx, row) in enumerate(df_valido.iterrows(), 1):
            lat, lon = row['Latitud'], row['Longitud']
            coordenadas_recorrido.append([lat, lon])
            
            # Crear contenido del popup con información detallada
            popup_html = f"""
            <div style="width: 300px;">
                <h4>Punto {i}</h4>
                <b>Fecha/Hora:</b> {row['Fecha_Hora_COL']}<br>
                <b>Coordenadas:</b> {lat:.6f}, {lon:.6f}<br>
                <b>Velocidad:</b> {row['Velocidad_kmh']} km/h<br>
                <b>Altitud:</b> {row['Altitud_m']} m<br>
                <b>Satélites:</b> {row['Satelites']}<br>
                <b>Odómetro:</b> {row['Odometro_km']} km<br>
                <b>Combustible:</b> {row['Combustible_pct']}%<br>
                <a href="https://maps.google.com/?q={lat},{lon}" target="_blank">Ver en Google Maps</a>
            </div>
            """
            
            # Determinar el color del marcador según la velocidad
            if row['Velocidad_kmh'] == 0:
                color = 'red'  # Detenido
                icon = 'pause'
            elif row['Velocidad_kmh'] < 10:
                color = 'orange'  # Lento
                icon = 'play'
            else:
                color = 'green'  # En movimiento
                icon = 'play'
            
            # Añadir marcador numerado
            folium.Marker(
                location=[lat, lon],
                popup=folium.Popup(popup_html, max_width=350),
                tooltip=f"Punto {i} - {row['Fecha_Hora_COL'].strftime('%H:%M:%S')}",
                icon=folium.Icon(
                    color=color,
                    icon=icon,
                    prefix='fa'
                )
            ).add_to(mapa)
            
            # Añadir etiqueta con el número del punto
            folium.CircleMarker(
                location=[lat, lon],
                radius=8,
                popup=f"Punto {i}",
                color='white',
                weight=2,
                fillColor=color,
                fillOpacity=0.8
            ).add_to(mapa)
            
            # Añadir número del punto como DivIcon
            folium.Marker(
                location=[lat, lon],
                icon=folium.DivIcon(
                    html=f'<div style="font-size: 10px; color: white; font-weight: bold; text-align: center; line-height: 16px;">{i}</div>',
                    icon_size=(16, 16),
                    icon_anchor=(8, 8)
                )
            ).add_to(mapa)
        
        # Añadir línea de recorrido
        if len(coordenadas_recorrido) > 1:
            folium.PolyLine(
                locations=coordenadas_recorrido,
                color='blue',
                weight=3,
                opacity=0.8,
                popup='Recorrido GPS'
            ).add_to(mapa)
            
            # Añadir línea animada (opcional)
            plugins.AntPath(
                locations=coordenadas_recorrido,
                color='red',
                weight=2,
                opacity=0.6,
                delay=400,
                dash_array=[10, 20]
            ).add_to(mapa)
        
        # Añadir marcadores especiales para inicio y fin
        if len(coordenadas_recorrido) > 0:
            # Marcador de inicio
            folium.Marker(
                location=coordenadas_recorrido[0],
                popup="🚩 INICIO del recorrido",
                tooltip="Punto de inicio",
                icon=folium.Icon(color='blue', icon='play')
            ).add_to(mapa)
            
            # Marcador de fin
            if len(coordenadas_recorrido) > 1:
                folium.Marker(
                    location=coordenadas_recorrido[-1],
                    popup="🏁 FIN del recorrido",
                    tooltip="Punto final",
                    icon=folium.Icon(color='purple', icon='stop')
                ).add_to(mapa)
        
        # Añadir información del recorrido
        info_html = f"""
        <div style="position: fixed; 
                    top: 10px; right: 10px; width: 250px; height: auto; 
                    background-color: white; border: 2px solid grey; z-index:9999; 
                    font-size: 12px; padding: 10px">
        <h4>Información del Recorrido</h4>
        <b>Total de puntos:</b> {len(df_valido)}<br>
        <b>Inicio:</b> {df_valido.iloc[0]['Fecha_Hora_COL'].strftime('%d/%m/%Y %H:%M:%S')}<br>
        <b>Fin:</b> {df_valido.iloc[-1]['Fecha_Hora_COL'].strftime('%d/%m/%Y %H:%M:%S')}<br>
        <b>Velocidad máx:</b> {df_valido['Velocidad_kmh'].max():.1f} km/h<br>
        <b>Odómetro final:</b> {df_valido['Odometro_km'].iloc[-1]:.1f} km<br>
        
        <br><b>Leyenda:</b><br>
        🔵 Inicio | 🟣 Fin<br>
        🔴 Detenido | 🟠 Lento | 🟢 En movimiento
        </div>
        """
        
        mapa.get_root().html.add_child(folium.Element(info_html))
        
        # Añadir control de capas
        folium.LayerControl().add_to(mapa)
        
        # Añadir medidor de distancia
        plugins.MeasureControl().add_to(mapa)
        
        # Añadir minimapa
        minimap = plugins.MiniMap()
        mapa.add_child(minimap)
        
        return mapa
        
    except Exception as e:
        print(f"Error al crear el mapa: {e}")
        return None

def main():
    """Función principal"""
    archivo_csv = "rastreo_gps_completo.csv"
    archivo_mapa = "mapa_recorrido_gps.html"
    
    print("=== VISUALIZADOR DE RECORRIDO GPS ===")
    print(f"Procesando archivo: {archivo_csv}")
    
    # Verificar que existe el archivo CSV
    if not os.path.exists(archivo_csv):
        print(f"Error: No se encuentra el archivo {archivo_csv}")
        return
    
    # Crear el mapa
    mapa = crear_mapa_recorrido(archivo_csv)
    
    if mapa is not None:
        # Guardar el mapa
        mapa.save(archivo_mapa)
        print(f"Mapa guardado como: {archivo_mapa}")
        
        # Abrir automáticamente en el navegador
        try:
            ruta_completa = os.path.abspath(archivo_mapa)
            webbrowser.open(f'file://{ruta_completa}')
            print("Abriendo mapa en el navegador...")
        except Exception as e:
            print(f"No se pudo abrir automáticamente el navegador: {e}")
            print(f"Puedes abrir manualmente el archivo: {archivo_mapa}")
    else:
        print("No se pudo crear el mapa")

if __name__ == "__main__":
    main()
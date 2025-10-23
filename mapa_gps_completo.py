import pandas as pd
import folium
from folium import plugins
import webbrowser
import os
import csv

def leer_csv_flexible(archivo_csv):
    """
    Lee el CSV de manera flexible, manejando filas con diferentes números de columnas
    """
    print("📖 Leyendo CSV de manera flexible...")
    
    # Primero, leemos manualmente para ver la estructura
    with open(archivo_csv, 'r', encoding='utf-8') as file:
        reader = csv.reader(file)
        headers = next(reader)  # Primera fila con headers
        print(f"Headers encontrados: {len(headers)} columnas")
        print(f"Headers: {headers}")
        
        filas_datos = []
        filas_procesadas = 0
        filas_saltadas = 0
        
        for i, fila in enumerate(reader, 1):
            filas_procesadas += 1
            
            # Si la fila tiene más columnas que los headers, truncar
            if len(fila) > len(headers):
                print(f"⚠️ Fila {i+1}: {len(fila)} campos, truncando a {len(headers)}")
                fila = fila[:len(headers)]
                
            # Si la fila tiene menos columnas, rellenar con valores vacíos
            elif len(fila) < len(headers):
                print(f"⚠️ Fila {i+1}: {len(fila)} campos, rellenando a {len(headers)}")
                fila.extend([''] * (len(headers) - len(fila)))
            
            filas_datos.append(fila)
            
            # Mostrar progreso cada 20 filas
            if filas_procesadas % 20 == 0:
                print(f"   Procesadas {filas_procesadas} filas...")
    
    print(f"✅ Total de filas procesadas: {filas_procesadas}")
    
    # Crear DataFrame
    df = pd.DataFrame(filas_datos, columns=headers)
    
    # Convertir tipos de datos
    try:
        df['Latitud'] = pd.to_numeric(df['Latitud'], errors='coerce')
        df['Longitud'] = pd.to_numeric(df['Longitud'], errors='coerce')
        df['Velocidad_kmh'] = pd.to_numeric(df['Velocidad_kmh'], errors='coerce')
        df['Fecha_Hora_COL'] = pd.to_datetime(df['Fecha_Hora_COL'], errors='coerce')
        
        # Convertir otras columnas numéricas
        columnas_numericas = ['Altitud_m', 'Angulo', 'Satelites', 'Prioridad', 'Odometro_km', 
                             'Voltaje_V', 'Combustible_pct', 'Temperatura_C', 'Tamaño_paquete_bytes', 'Posicion_buffer']
        
        for col in columnas_numericas:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce')
                
    except Exception as e:
        print(f"⚠️ Error al convertir tipos: {e}")
    
    return df

def main():
    """Función principal para crear el mapa de recorrido GPS"""
    archivo_csv = "rastreo_gps_completo.csv"
    archivo_mapa = "mapa_recorrido_gps.html"
    
    print("=== VISUALIZADOR DE RECORRIDO GPS (VERSIÓN MEJORADA) ===")
    print(f"Procesando archivo: {archivo_csv}")
    
    try:
        # Leer el archivo CSV con manejo flexible
        df = leer_csv_flexible(archivo_csv)
        
        print(f"📊 Archivo CSV leído exitosamente. Total de filas: {len(df)}")
        
        # Filtrar datos válidos (sin coordenadas 0,0 y con valores reales)
        df_valido = df[(df['Latitud'] != 0.0) & (df['Longitud'] != 0.0) & 
                      (df['Latitud'].notna()) & (df['Longitud'].notna()) &
                      (df['Latitud'] != '') & (df['Longitud'] != '')].copy()
        
        if df_valido.empty:
            print("❌ No se encontraron coordenadas válidas en el archivo")
            return
            
        print(f"✅ Se encontraron {len(df_valido)} puntos válidos de GPS")
        
        # Ordenar por fecha y hora
        df_valido = df_valido.sort_values('Fecha_Hora_COL').reset_index(drop=True)
        
        # Calcular el centro del mapa
        lat_centro = df_valido['Latitud'].mean()
        lon_centro = df_valido['Longitud'].mean()
        
        print(f"📍 Centro del mapa: {lat_centro:.6f}, {lon_centro:.6f}")
        
        # Crear el mapa base centrado en la ubicación
        mapa = folium.Map(
            location=[lat_centro, lon_centro],
            zoom_start=15,
            tiles='OpenStreetMap'
        )
        
        # Crear grupos de capas para filtrar por tipo de punto
        grupo_detenidos = folium.FeatureGroup(name='🔴 Detenidos (0 km/h)', show=True)
        grupo_lentos = folium.FeatureGroup(name='🟠 Lentos (<15 km/h)', show=True)
        grupo_rapidos = folium.FeatureGroup(name='🟢 Rápidos (≥15 km/h)', show=True)
        grupo_lineas = folium.FeatureGroup(name='🛣️ Líneas de recorrido', show=True)
        grupo_especiales = folium.FeatureGroup(name='🚩 Inicio/Fin', show=True)
        
        # Preparar las coordenadas para la línea de recorrido
        coordenadas_recorrido = []
        coordenadas_detenidos = []
        coordenadas_lentos = []
        coordenadas_rapidos = []
        
        print(f"🗺️ Añadiendo {len(df_valido)} puntos al mapa con filtros...")
        
        # Contadores por tipo
        contadores = {'detenidos': 0, 'lentos': 0, 'rapidos': 0}
        puntos_añadidos = 0
        # Añadir TODOS los marcadores numerados organizados por grupos
        for i, row in df_valido.iterrows():
            lat, lon = float(row['Latitud']), float(row['Longitud'])
            coordenadas_recorrido.append([lat, lon])
            puntos_añadidos += 1
            
            # Crear contenido del popup
            fecha_formateada = row['Fecha_Hora_COL'].strftime('%d/%m/%Y %H:%M:%S') if pd.notna(row['Fecha_Hora_COL']) else 'N/A'
            
            # Determinar el color y grupo según la velocidad
            velocidad = row['Velocidad_kmh'] if pd.notna(row['Velocidad_kmh']) else 0
            
            if velocidad == 0:
                color = 'red'
                tipo_punto = 'Detenido'
                grupo_actual = grupo_detenidos
                coordenadas_detenidos.append([lat, lon])
                contadores['detenidos'] += 1
            elif velocidad < 15:
                color = 'orange'
                tipo_punto = 'Lento'
                grupo_actual = grupo_lentos
                coordenadas_lentos.append([lat, lon])
                contadores['lentos'] += 1
            else:
                color = 'green'
                tipo_punto = 'Rápido'
                grupo_actual = grupo_rapidos
                coordenadas_rapidos.append([lat, lon])
                contadores['rapidos'] += 1
            
            popup_content = f"""
            <div style="width: 300px; font-family: Arial;">
                <h4 style="margin: 0; color: #2E86AB;">📍 Punto {puntos_añadidos} de {len(df_valido)}</h4>
                <div style="background: {color}; color: white; padding: 3px 8px; border-radius: 15px; display: inline-block; margin: 5px 0;">
                    <b>{tipo_punto}: {velocidad} km/h</b>
                </div>
                <hr style="margin: 5px 0;">
                <b>� IMEI:</b> {row.get('IMEI', 'N/A')}<br>
                <b>�🕒 Fecha/Hora:</b> {fecha_formateada}<br>
                <b>📍 Coordenadas:</b> {lat:.6f}, {lon:.6f}<br>
                <b>🚗 Velocidad:</b> {velocidad} km/h<br>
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
            
            # Crear un marcador más visible y distinguible
            # Círculo principal más grande
            folium.CircleMarker(
                location=[lat, lon],
                radius=15,
                popup=folium.Popup(popup_content, max_width=350),
                tooltip=f"Punto {puntos_añadidos}: {tipo_punto} - {velocidad} km/h - IMEI: {row.get('IMEI', 'N/A')} - {fecha_formateada}",
                color='black',
                weight=3,
                fillColor=color,
                fillOpacity=0.8
            ).add_to(grupo_actual)
            
            # Círculo interno con el número
            folium.CircleMarker(
                location=[lat, lon],
                radius=10,
                color='white',
                weight=1,
                fillColor='white',
                fillOpacity=1.0
            ).add_to(grupo_actual)
            
            # Número del punto bien visible
            folium.Marker(
                location=[lat, lon],
                icon=folium.DivIcon(
                    html=f'<div style="font-size: 12px; color: black; font-weight: bold; text-align: center; line-height: 20px; font-family: Arial;">{puntos_añadidos}</div>',
                    icon_size=(20, 20),
                    icon_anchor=(10, 10)
                )
            ).add_to(grupo_actual)
            
            # Mostrar progreso cada 10 puntos
            if puntos_añadidos % 10 == 0:
                print(f"  ✅ Procesados {puntos_añadidos}/{len(df_valido)} puntos...")
        
        # Añadir todos los grupos al mapa
        grupo_detenidos.add_to(mapa)
        grupo_lentos.add_to(mapa)
        grupo_rapidos.add_to(mapa)
        grupo_lineas.add_to(mapa)
        grupo_especiales.add_to(mapa)
        
        print(f"✅ Total de puntos añadidos al mapa: {puntos_añadidos}")
        print(f"   🔴 Detenidos: {contadores['detenidos']}")
        print(f"   🟠 Lentos: {contadores['lentos']}")
        print(f"   🟢 Rápidos: {contadores['rapidos']}")
        
        # Añadir líneas de recorrido separadas por tipo (opcional)
        if len(coordenadas_recorrido) > 1:
            print("🛣️ Creando líneas de recorrido...")
            
            # Línea principal del recorrido completo
            folium.PolyLine(
                locations=coordenadas_recorrido,
                color='#2E86AB',
                weight=4,
                opacity=0.8,
                popup='🛣️ Recorrido GPS - Línea completa'
            ).add_to(grupo_lineas)
            
            # Líneas específicas por tipo de velocidad (opcionales)
            if coordenadas_detenidos:
                for i, coord in enumerate(coordenadas_detenidos):
                    folium.CircleMarker(
                        location=coord,
                        radius=3,
                        color='darkred',
                        fillColor='red',
                        fillOpacity=0.3,
                        popup=f'Punto detenido {i+1}'
                    ).add_to(grupo_lineas)
            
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
                ).add_to(grupo_lineas)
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
                    {df_valido.iloc[0]['Fecha_Hora_COL'].strftime('%d/%m/%Y %H:%M:%S') if pd.notna(df_valido.iloc[0]['Fecha_Hora_COL']) else 'N/A'}
                </div>
                """,
                tooltip="🚩 Punto de INICIO del recorrido",
                icon=folium.Icon(color='blue', icon='play', prefix='fa')
            ).add_to(grupo_especiales)
            
            # Marcador de FIN (solo si hay más de un punto)
            if len(coordenadas_recorrido) > 1:
                folium.Marker(
                    location=coordenadas_recorrido[-1],
                    popup=f"""
                    <div style="text-align: center;">
                        <h3 style="color: #F44336;">🏁 FIN</h3>
                        <b>Último punto del recorrido</b><br>
                        {df_valido.iloc[-1]['Fecha_Hora_COL'].strftime('%d/%m/%Y %H:%M:%S') if pd.notna(df_valido.iloc[-1]['Fecha_Hora_COL']) else 'N/A'}
                    </div>
                    """,
                    tooltip="🏁 Punto FINAL del recorrido",
                    icon=folium.Icon(color='purple', icon='stop', prefix='fa')
                ).add_to(grupo_especiales)
        
        # Panel de información del recorrido
        inicio = df_valido.iloc[0]['Fecha_Hora_COL'] if pd.notna(df_valido.iloc[0]['Fecha_Hora_COL']) else None
        fin = df_valido.iloc[-1]['Fecha_Hora_COL'] if pd.notna(df_valido.iloc[-1]['Fecha_Hora_COL']) else None
        
        if inicio and fin:
            duracion = fin - inicio
            duracion_str = str(duracion).split('.')[0]
        else:
            duracion_str = "N/A"
        
        info_html = f"""
        <div style="position: fixed; 
                    top: 10px; right: 10px; width: 320px; 
                    background-color: white; border: 2px solid #2E86AB; 
                    border-radius: 10px; z-index:9999; 
                    font-size: 13px; padding: 15px; box-shadow: 0 4px 8px rgba(0,0,0,0.1);">
        
        <h3 style="margin: 0 0 10px 0; color: #2E86AB; text-align: center;">
            📊 Resumen del Recorrido
        </h3>
        
        <b>📍 TOTAL de puntos GPS:</b> {len(df_valido)}<br>
        <b>📊 Puntos mostrados en mapa:</b> {puntos_añadidos}<br><br>
        
        <b>� Filtros disponibles:</b><br>
        <span style="color: red;">🔴</span> Detenidos: {contadores['detenidos']} puntos<br>
        <span style="color: orange;">🟠</span> Lentos: {contadores['lentos']} puntos<br>
        <span style="color: green;">🟢</span> Rápidos: {contadores['rapidos']} puntos<br><br>
        
        <b>�🕒 Inicio:</b> {inicio.strftime('%d/%m/%Y %H:%M') if inicio else 'N/A'}<br>
        <b>🕒 Fin:</b> {fin.strftime('%d/%m/%Y %H:%M') if fin else 'N/A'}<br>
        <b>⏱️ Duración:</b> {duracion_str}<br>
        <b>🚗 Velocidad máx:</b> {df_valido['Velocidad_kmh'].max():.0f} km/h<br>
        <b>🛣️ Odómetro final:</b> {df_valido['Odometro_km'].iloc[-1]:.1f} km<br>
        
        <hr style="margin: 10px 0;">
        <b>�️ CONTROL DE FILTROS:</b><br>
        <small>Usa el panel de capas <b>↗️</b> para:<br>
        • ✅ Mostrar/Ocultar puntos detenidos<br>
        • ✅ Mostrar/Ocultar puntos lentos<br>
        • ✅ Mostrar/Ocultar puntos rápidos<br>
        • ✅ Mostrar/Ocultar líneas de recorrido<br>
        • ✅ Mostrar/Ocultar marcadores inicio/fin</small>
        
        <hr style="margin: 10px 0;">
        <small><b>💡 Tip:</b> Haz clic en los círculos numerados<br>para ver información detallada de cada punto</small>
        
        </div>
        """
        
        mapa.get_root().html.add_child(folium.Element(info_html))
        
        # Añadir control de capas (IMPORTANTE: esto muestra el panel de filtros)
        control_capas = folium.LayerControl(
            position='topleft',
            collapsed=False,
            autoZIndex=True,
            hideSingleBase=True
        )
        control_capas.add_to(mapa)
        
        # Añadir CSS personalizado para mejorar la visibilidad del panel de capas
        css_personalizado = """
        <style>
        .leaflet-control-layers {
            background: white !important;
            border: 3px solid #FF6B6B !important;
            border-radius: 12px !important;
            box-shadow: 0 6px 15px rgba(0,0,0,0.3) !important;
            font-size: 16px !important;
            padding: 15px !important;
            min-width: 250px !important;
            z-index: 10000 !important;
        }
        .leaflet-control-layers-toggle {
            background-color: #FF6B6B !important;
            border-radius: 8px !important;
            width: 40px !important;
            height: 40px !important;
            font-size: 20px !important;
        }
        .leaflet-control-layers label {
            font-weight: bold !important;
            margin: 8px 0 !important;
            font-size: 14px !important;
            color: #333 !important;
            cursor: pointer !important;
        }
        .leaflet-control-layers input[type="checkbox"] {
            width: 18px !important;
            height: 18px !important;
            margin-right: 10px !important;
        }
        </style>
        """
        mapa.get_root().html.add_child(folium.Element(css_personalizado))
        
        # Añadir un panel de filtros personalizado funcional
        boton_filtros = f"""
       
        
        <script>
        // Variables para almacenar referencias a los grupos de capas
        var layerGroups = {{}};
        var map;
        
        // Esperar a que el mapa se cargue
        setTimeout(function() {{
            // Encontrar el mapa en las variables globales
            for (var key in window) {{
                if (key.startsWith('map_') && window[key] && window[key].eachLayer) {{
                    map = window[key];
                    break;
                }}
            }}
            
            if (map) {{
                // Buscar y almacenar referencias a los grupos de capas
                map.eachLayer(function(layer) {{
                    if (layer.options && layer.options.name) {{
                        layerGroups[layer.options.name] = layer;
                    }}
                }});
                
                console.log('Grupos de capas encontrados:', Object.keys(layerGroups));
            }}
        }}, 2000);
        
        // Función para aplicar filtros
        function aplicarFiltros() {{
            if (!map) {{
                alert('⚠️ El mapa aún no está completamente cargado. Espera un momento e intenta de nuevo.');
                return;
            }}
            
            // Obtener estado de los checkboxes
            var filtros = {{
                '🔴 Detenidos (0 km/h)': document.getElementById('check-detenidos').checked,
                '🟠 Lentos (<15 km/h)': document.getElementById('check-lentos').checked,
                '🟢 Rápidos (≥15 km/h)': document.getElementById('check-rapidos').checked,
                '🛣️ Líneas de recorrido': document.getElementById('check-lineas').checked,
                '🚩 Inicio/Fin': document.getElementById('check-especiales').checked
            }};
            
            var capasAfectadas = 0;
            var capasVisibles = 0;
            
            // Aplicar filtros
            Object.keys(filtros).forEach(function(nombreCapa) {{
                if (layerGroups[nombreCapa]) {{
                    capasAfectadas++;
                    if (filtros[nombreCapa]) {{
                        if (!map.hasLayer(layerGroups[nombreCapa])) {{
                            map.addLayer(layerGroups[nombreCapa]);
                        }}
                        capasVisibles++;
                    }} else {{
                        if (map.hasLayer(layerGroups[nombreCapa])) {{
                            map.removeLayer(layerGroups[nombreCapa]);
                        }}
                    }}
                }}
            }});
            
            // Mensaje de confirmación
            alert('✅ Filtros aplicados exitosamente!\\n\\n' +
                  'Capas procesadas: ' + capasAfectadas + '\\n' +
                  'Capas visibles: ' + capasVisibles + '\\n\\n' +
                  '💡 Tip: Puedes cambiar los filtros y aplicar nuevamente.');
        }}
        
        // Funciones auxiliares
        function toggleTodo(mostrar) {{
            document.getElementById('check-detenidos').checked = mostrar;
            document.getElementById('check-lentos').checked = mostrar;
            document.getElementById('check-rapidos').checked = mostrar;
            document.getElementById('check-lineas').checked = mostrar;
            document.getElementById('check-especiales').checked = mostrar;
            aplicarFiltros();
        }}
        
        // Función para mostrar solo un tipo
        function mostrarSolo(tipo) {{
            // Primero ocultar todo
            toggleTodo(false);
            // Luego mostrar solo el tipo seleccionado
            document.getElementById('check-' + tipo).checked = true;
            aplicarFiltros();
        }}
        </script>
        """
        mapa.get_root().html.add_child(folium.Element(boton_filtros))
        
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
        
        print("\n🎉 ¡Mapa con filtros creado exitosamente!")
        print(f"📊 Estadísticas del recorrido:")
        print(f"   • Total de registros en CSV: {len(df)}")
        print(f"   • Puntos válidos (con GPS): {len(df_valido)}")
        print(f"   • Puntos añadidos al mapa: {puntos_añadidos}")
        print(f"   🔴 Puntos detenidos (0 km/h): {contadores['detenidos']}")
        print(f"   🟠 Puntos lentos (<15 km/h): {contadores['lentos']}")
        print(f"   🟢 Puntos rápidos (≥15 km/h): {contadores['rapidos']}")
        print(f"   • Duración del recorrido: {duracion_str}")
        print(f"   • Velocidad máxima: {df_valido['Velocidad_kmh'].max():.0f} km/h")
        print("\n🎛️ CONTROLES DE FILTRADO disponibles:")
        print("   - Panel de capas (esquina superior derecha del mapa)")
        print("   - Puedes activar/desactivar cada tipo de punto:")
        print("     ✅ 🔴 Detenidos (0 km/h)")
        print("     ✅ � Lentos (<15 km/h)")
        print("     ✅ 🟢 Rápidos (≥15 km/h)")
        print("     ✅ 🛣️ Líneas de recorrido")
        print("     ✅ 🚩 Marcadores inicio/fin")
        print("\n�💡 En el mapa puedes:")
        print("   - Usar el PANEL DE CAPAS para filtrar tipos de puntos")
        print("   - Hacer clic en los CÍRCULOS NUMERADOS para ver información detallada")
        print("   - Ver la línea azul que conecta todo el recorrido en orden")
        print("   - Seguir la línea roja animada que muestra la dirección")
        print("   - Usar las herramientas de medición y zoom")
        print(f"   - Los números en los círculos van del 1 al {puntos_añadidos}")
        print("\n🔥 ¡NOVEDAD! Ahora puedes ocultar los puntos que no quieras ver usando los filtros")
        
    except Exception as e:
        print(f"❌ Error al procesar el archivo: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
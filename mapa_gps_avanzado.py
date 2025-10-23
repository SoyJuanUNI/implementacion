#!/usr/bin/env python3
# -*- coding: utf-8 -*-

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
    """Función principal para crear el mapa de recorrido GPS con filtros avanzados"""
    archivo_csv = "rastreo_gps_completo.csv"
    archivo_mapa = "mapa_recorrido_gps.html"
    
    print("=== VISUALIZADOR GPS CON FILTROS AVANZADOS ===")
    print(f"Procesando archivo: {archivo_csv}")
    
    try:
        # Leer el archivo CSV con manejo flexible
        df = leer_csv_flexible(archivo_csv)
        
        print(f"📊 Archivo CSV leído exitosamente. Total de filas: {len(df)}")
        
        # Filtrar datos válidos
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
        
        # Crear el mapa base
        mapa = folium.Map(
            location=[lat_centro, lon_centro],
            zoom_start=15,
            tiles='OpenStreetMap'
        )
        
        # Crear grupos de capas
        grupo_detenidos = folium.FeatureGroup(name='Detenidos (0 km/h)', show=True)
        grupo_lentos = folium.FeatureGroup(name='Lentos (<15 km/h)', show=True)
        grupo_rapidos = folium.FeatureGroup(name='Rapidos (>=15 km/h)', show=True)
        grupo_lineas = folium.FeatureGroup(name='Lineas de recorrido', show=True)
        grupo_especiales = folium.FeatureGroup(name='Inicio/Fin', show=True)
        
        # Variables para almacenar coordenadas
        coordenadas_recorrido = []
        contadores = {'detenidos': 0, 'lentos': 0, 'rapidos': 0}
        puntos_añadidos = 0
        
        # Añadir TODOS los marcadores con IDs únicos
        print(f"🗺️ Añadiendo {len(df_valido)} puntos al mapa...")
        
        for i, row in df_valido.iterrows():
            lat, lon = float(row['Latitud']), float(row['Longitud'])
            coordenadas_recorrido.append([lat, lon])
            puntos_añadidos += 1
            
            # Información del punto
            fecha_formateada = row['Fecha_Hora_COL'].strftime('%d/%m/%Y %H:%M:%S') if pd.notna(row['Fecha_Hora_COL']) else 'N/A'
            velocidad = row['Velocidad_kmh'] if pd.notna(row['Velocidad_kmh']) else 0
            imei = row.get('IMEI', 'N/A')
            
            # Determinar grupo por velocidad
            if velocidad == 0:
                color = 'red'
                tipo_punto = 'Detenido'
                grupo_actual = grupo_detenidos
                contadores['detenidos'] += 1
            elif velocidad < 15:
                color = 'orange'
                tipo_punto = 'Lento'
                grupo_actual = grupo_lentos
                contadores['lentos'] += 1
            else:
                color = 'green'
                tipo_punto = 'Rapido'
                grupo_actual = grupo_rapidos
                contadores['rapidos'] += 1
            
            # Popup con información detallada
            popup_content = f"""
            <div style="width: 300px; font-family: Arial;">
                <h4 style="margin: 0; color: #2E86AB;">Punto {puntos_añadidos} de {len(df_valido)}</h4>
                <div style="background: {color}; color: white; padding: 3px 8px; border-radius: 15px; display: inline-block; margin: 5px 0;">
                    <b>{tipo_punto}: {velocidad} km/h</b>
                </div>
                <hr style="margin: 5px 0;">
                <b>IMEI:</b> {imei}<br>
                <b>Fecha/Hora:</b> {fecha_formateada}<br>
                <b>Coordenadas:</b> {lat:.6f}, {lon:.6f}<br>
                <b>Velocidad:</b> {velocidad} km/h<br>
                <b>Altitud:</b> {row['Altitud_m']} m<br>
                <b>Satelites:</b> {row['Satelites']}<br>
                <b>Odometro:</b> {row['Odometro_km']} km<br>
                <hr style="margin: 5px 0;">
                <a href="https://maps.google.com/?q={lat},{lon}" target="_blank" 
                   style="color: #2E86AB; text-decoration: none;">
                   Ver en Google Maps
                </a>
            </div>
            """
            
            # Crear marcador con ID único para filtrado
            marcador = folium.CircleMarker(
                location=[lat, lon],
                radius=15,
                popup=folium.Popup(popup_content, max_width=350),
                tooltip=f"Punto {puntos_añadidos}: {tipo_punto} - {velocidad} km/h - IMEI: {imei}",
                color='black',
                weight=3,
                fillColor=color,
                fillOpacity=0.8,
                className=f'punto-{puntos_añadidos}'  # Clase CSS para identificar el punto
            )
            marcador.add_to(grupo_actual)
            
            # Número del punto
            folium.Marker(
                location=[lat, lon],
                icon=folium.DivIcon(
                    html=f'<div style="font-size: 12px; color: black; font-weight: bold; text-align: center; line-height: 20px; font-family: Arial;" class="numero-{puntos_añadidos}">{puntos_añadidos}</div>',
                    icon_size=(20, 20),
                    icon_anchor=(10, 10)
                )
            ).add_to(grupo_actual)
            
            if puntos_añadidos % 10 == 0:
                print(f"  ✅ Procesados {puntos_añadidos}/{len(df_valido)} puntos...")
        
        # Añadir grupos al mapa
        grupo_detenidos.add_to(mapa)
        grupo_lentos.add_to(mapa)
        grupo_rapidos.add_to(mapa)
        grupo_lineas.add_to(mapa)
        grupo_especiales.add_to(mapa)
        
        print(f"✅ Total de puntos añadidos: {puntos_añadidos}")
        print(f"   🔴 Detenidos: {contadores['detenidos']}")
        print(f"   🟠 Lentos: {contadores['lentos']}")
        print(f"   🟢 Rápidos: {contadores['rapidos']}")
        
        # Línea de recorrido
        if len(coordenadas_recorrido) > 1:
            folium.PolyLine(
                locations=coordenadas_recorrido,
                color='#2E86AB',
                weight=4,
                opacity=0.8,
                popup='Recorrido GPS completo'
            ).add_to(grupo_lineas)
        
        # Marcadores de inicio y fin
        if len(coordenadas_recorrido) > 0:
            # Inicio
            folium.Marker(
                location=coordenadas_recorrido[0],
                popup="INICIO del recorrido",
                tooltip="Punto de INICIO",
                icon=folium.Icon(color='blue', icon='play', prefix='fa')
            ).add_to(grupo_especiales)
            
            # Fin
            if len(coordenadas_recorrido) > 1:
                folium.Marker(
                    location=coordenadas_recorrido[-1],
                    popup="FIN del recorrido",
                    tooltip="Punto FINAL",
                    icon=folium.Icon(color='purple', icon='stop', prefix='fa')
                ).add_to(grupo_especiales)
        
        # Panel de control avanzado
        inicio = df_valido.iloc[0]['Fecha_Hora_COL'] if pd.notna(df_valido.iloc[0]['Fecha_Hora_COL']) else None
        fin = df_valido.iloc[-1]['Fecha_Hora_COL'] if pd.notna(df_valido.iloc[-1]['Fecha_Hora_COL']) else None
        
        if inicio and fin:
            duracion = fin - inicio
            duracion_str = str(duracion).split('.')[0]
        else:
            duracion_str = "N/A"
        
        panel_html = f"""
        <div style="position: fixed; 
                    top: 10px; right: 10px; width: 380px; 
                    background-color: white; border: 2px solid #2E86AB; 
                    border-radius: 10px; z-index:9999; 
                    font-size: 14px; padding: 15px; box-shadow: 0 4px 8px rgba(0,0,0,0.1);">
        
        <h3 style="margin: 0 0 10px 0; color: #2E86AB; text-align: center;">
            📊 Control GPS Avanzado
        </h3>
        
        <div style="background: #f0f8ff; padding: 10px; border-radius: 5px; margin: 10px 0;">
            <b>🔢 FILTRO POR NÚMEROS:</b><br>
            <label>Desde punto:</label>
            <input type="number" id="punto-desde" min="1" max="{puntos_añadidos}" value="1" 
                   style="width: 70px; margin: 3px; padding: 2px;">
            <label>Hasta:</label>
            <input type="number" id="punto-hasta" min="1" max="{puntos_añadidos}" value="{puntos_añadidos}" 
                   style="width: 70px; margin: 3px; padding: 2px;">
            <br>
            <button onclick="aplicarFiltroRango()" 
                    style="background: #4CAF50; color: white; border: none; padding: 8px 12px; 
                           border-radius: 4px; cursor: pointer; margin: 5px 2px; font-size: 12px;">
                📍 Aplicar Rango
            </button>
            <button onclick="mostrarTodos()" 
                    style="background: #2196F3; color: white; border: none; padding: 8px 12px; 
                           border-radius: 4px; cursor: pointer; margin: 5px 2px; font-size: 12px;">
                👀 Ver Todos
            </button>
            <br>
            <button onclick="mostrarUltimos10()" 
                    style="background: #FF9800; color: white; border: none; padding: 6px 10px; 
                           border-radius: 3px; cursor: pointer; margin: 2px; font-size: 11px;">
                🔟 Últimos 10
            </button>
            <button onclick="mostrarUltimos20()" 
                    style="background: #9C27B0; color: white; border: none; padding: 6px 10px; 
                           border-radius: 3px; cursor: pointer; margin: 2px; font-size: 11px;">
                2️⃣0️⃣ Últimos 20
            </button>
            <br>
            <small>💡 Ejemplo: Del 90 al 95 para ver solo esos 6 puntos</small>
        </div>
        
        <div style="background: #fff8dc; padding: 8px; border-radius: 5px; margin: 10px 0;">
            <b>📈 ESTADÍSTICAS:</b><br>
            <b>📍 Total puntos:</b> {len(df_valido)}<br>
            <b>🔴 Detenidos:</b> {contadores['detenidos']} | 
            <b>🟠 Lentos:</b> {contadores['lentos']} | 
            <b>🟢 Rápidos:</b> {contadores['rapidos']}<br>
            <b>⏱️ Duración:</b> {duracion_str}<br>
            <b>🚗 Vel. máx:</b> {df_valido['Velocidad_kmh'].max():.0f} km/h
        </div>
        
        <div style="font-size: 12px; color: #666;">
            <b>🕹️ CONTROLES:</b><br>
            • Panel de capas ↖️ para filtros por velocidad<br>
            • Filtros numéricos ☝️ para rangos específicos<br>
            • Combina ambos tipos de filtros para análisis detallado
        </div>
        
        </div>
        """
        
        mapa.get_root().html.add_child(folium.Element(panel_html))
        
        # JavaScript para filtros por rango
        script_filtros = f"""
        <script>
        var totalPuntos = {puntos_añadidos};
        var map;
        var layerGroups = {{}};
        
        // Esperar a que el mapa se cargue
        setTimeout(function() {{
            // Encontrar el mapa
            for (var key in window) {{
                if (key.startsWith('map_') && window[key] && window[key].eachLayer) {{
                    map = window[key];
                    break;
                }}
            }}
            
            if (map) {{
                // Buscar grupos de capas
                map.eachLayer(function(layer) {{
                    if (layer.options && layer.options.name) {{
                        layerGroups[layer.options.name] = layer;
                    }}
                }});
                console.log('Mapa y capas cargados correctamente');
            }}
        }}, 2000);
        
        function aplicarFiltroRango() {{
            if (!map) {{
                alert('⚠️ El mapa aún no está cargado. Espera un momento.');
                return;
            }}
            
            var desde = parseInt(document.getElementById('punto-desde').value);
            var hasta = parseInt(document.getElementById('punto-hasta').value);
            
            if (desde > hasta) {{
                alert('❌ El número "desde" debe ser menor o igual que "hasta"');
                return;
            }}
            
            if (desde < 1 || hasta > totalPuntos) {{
                alert('❌ Los números deben estar entre 1 y ' + totalPuntos);
                return;
            }}
            
            // Ocultar todos los puntos primero
            ocultarTodosLosPuntos();
            
            // Mostrar solo los puntos en el rango
            var puntosVisibles = 0;
            for (var i = desde; i <= hasta; i++) {{
                mostrarPunto(i);
                puntosVisibles++;
            }}
            
            alert('✅ Mostrando puntos del ' + desde + ' al ' + hasta + '\\n' +
                  'Total de puntos visibles: ' + puntosVisibles);
        }}
        
        function mostrarTodos() {{
            if (!map) {{
                alert('⚠️ El mapa aún no está cargado. Espera un momento.');
                return;
            }}
            
            // Mostrar todos los puntos
            for (var i = 1; i <= totalPuntos; i++) {{
                mostrarPunto(i);
            }}
            
            // Restaurar valores por defecto
            document.getElementById('punto-desde').value = 1;
            document.getElementById('punto-hasta').value = totalPuntos;
            
            alert('✅ Mostrando todos los ' + totalPuntos + ' puntos');
        }}
        
        function mostrarUltimos10() {{
            var inicio = Math.max(1, totalPuntos - 9);
            document.getElementById('punto-desde').value = inicio;
            document.getElementById('punto-hasta').value = totalPuntos;
            aplicarFiltroRango();
        }}
        
        function mostrarUltimos20() {{
            var inicio = Math.max(1, totalPuntos - 19);
            document.getElementById('punto-desde').value = inicio;
            document.getElementById('punto-hasta').value = totalPuntos;
            aplicarFiltroRango();
        }}
        
        function ocultarTodosLosPuntos() {{
            // Ocultar todos los elementos con las clases de puntos
            for (var i = 1; i <= totalPuntos; i++) {{
                var elementos = document.querySelectorAll('.punto-' + i + ', .numero-' + i);
                elementos.forEach(function(el) {{
                    if (el.style) {{
                        el.style.display = 'none';
                    }}
                    // También buscar en elementos padre de Leaflet
                    var parent = el.closest('.leaflet-marker-icon, .leaflet-interactive');
                    if (parent && parent.style) {{
                        parent.style.display = 'none';
                    }}
                }});
            }}
        }}
        
        function mostrarPunto(numero) {{
            var elementos = document.querySelectorAll('.punto-' + numero + ', .numero-' + numero);
            elementos.forEach(function(el) {{
                if (el.style) {{
                    el.style.display = 'block';
                }}
                // También mostrar elementos padre de Leaflet
                var parent = el.closest('.leaflet-marker-icon, .leaflet-interactive');
                if (parent && parent.style) {{
                    parent.style.display = 'block';
                }}
            }});
        }}
        </script>
        """
        
        mapa.get_root().html.add_child(folium.Element(script_filtros))
        
        # Control de capas
        folium.LayerControl(
            position='topleft',
            collapsed=False,
            autoZIndex=True
        ).add_to(mapa)
        
        # Guardar mapa
        mapa.save(archivo_mapa)
        print(f"✅ Mapa guardado como: {archivo_mapa}")
        
        # Abrir en navegador
        try:
            ruta_completa = os.path.abspath(archivo_mapa)
            webbrowser.open(f'file:///{ruta_completa}')
            print("🌐 Abriendo mapa en el navegador...")
        except Exception as e:
            print(f"⚠️ No se pudo abrir automáticamente: {e}")
        
        print("\n🎉 ¡Mapa con filtros por números creado exitosamente!")
        print(f"🔢 NUEVAS FUNCIONALIDADES:")
        print(f"   • Filtro por rango de números (ej: puntos 90-95)")
        print(f"   • Botones rápidos: Últimos 10, Últimos 20")
        print(f"   • Botón 'Ver Todos' para resetear filtros")
        print(f"   • Panel de control mejorado con estadísticas")
        print(f"\n💡 EJEMPLOS DE USO:")
        print(f"   - Para ver solo los últimos movimientos: usa 'Últimos 10'")
        print(f"   - Para analizar un período específico: pon desde {puntos_añadidos-20} hasta {puntos_añadidos}")
        print(f"   - Para ver movimiento reciente: desde 90 hasta {puntos_añadidos}")
        print(f"   - Combina con filtros de velocidad para análisis detallado")
        
    except Exception as e:
        print(f"❌ Error al procesar el archivo: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
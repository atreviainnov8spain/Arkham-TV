# Historial de Arkham TV

## macOS 1.12.3 y Linux 1.12.16

- El Hauppauge WinTV-soloHD mantiene la sintonización DVB-T, DVB-T2 y DVB-C. Los canales se eligen desde la aplicación. Se retiran el control por mando Hauppauge y su mapa de teclas. El soloHD utiliza el firmware del sistema en Linux.

## 1.12.15 · Linux ARM64 / Intel-AMD

- Compatibilidad con el Hauppauge WinTV-soloHD USB 2040:8268 mediante Linux DVB. Permite buscar TDT/T2 y sintonizar DVB-C en abierto indicando frecuencia y tasa de símbolos.
- Preparación de firmware y asignación de los botones CH+ y CH− del mando en Ubuntu, con soporte en el reproductor de escritorio y en Snap.

## 1.12.14 · Linux ARM64 / Intel-AMD

**Revisión 2.** El directo mantiene la sincronía de audio y vídeo al sintonizar entre fotogramas clave. Las marcas de tiempo se guardan sobre un reloj común en los fragmentos, también en la salida móvil.

- **Calidad de grabación Automática.** Conserva el vídeo H.264 compatible de la emisión en el MP4 con la pista de audio elegida. Para otros formatos usa el perfil de compatibilidad de 1080p. Las preferencias de resolución y las grabaciones ya programadas conservan su configuración.
- **Intel y AMD.** FFmpeg y x264 vuelven a seleccionar en ejecución las rutinas multimedia optimizadas que admite cada CPU. La compilación de distribución requiere NASM.
- **Reproductor Linux.** Los segmentos de vídeo y las partes solicitadas al buscar en una grabación se sirven desde el archivo. En pantalla completa y cuando los medidores están fuera de vista, la interfaz suspende sus consultas de niveles.

## 1.12.13 · Linux ARM64 / Intel-AMD

Revisión 2:

- El directo H.264 compatible usa el vídeo original sin decodificarlo y recodificarlo en FFmpeg. Se mantienen el procesamiento de audio y los medidores.
- Conversión de compatibilidad automática para formatos no admitidos, errores del reproductor o retardo de audio negativo.
- Compartir en el móvil crea una salida compatible independiente solo mientras está activo, conservando el directo y la transcripción.
- El diagnóstico identifica la ruta de vídeo activa y la causa de una conversión de compatibilidad.

- Carpeta de grabación por defecto según XDG y migración de destinos antiguos sin mover archivos existentes.
- La protección de reproducción suspende y reanuda la inferencia sin descartar su progreso.
- Hilos de codificación acotados, menor prioridad de grabación y buffer del directo ampliado para picos de carga.
- Diagnóstico de modelos y motores sin incluir contenido de grabaciones o transcripciones.

## 1.12.1 · Solsticio en Arkham

Revisión 2: recursos ilustrados fieles a la propuesta aprobada, con transparencias, volumen, pino y luces cálidas.

- Emblema de Cthulhu navideño, guirnalda y árbol de tentáculos adaptados a cada tema.
- Activación automática anual del 20 de noviembre al 8 de enero inclusive, según la fecha local.
- Elementos estáticos sin interacción, fuera del vídeo y de sus controles. El árbol aparece solo si queda espacio libre.
- Mismas funciones y motores de recepción, reproducción, grabación e IA de la 1.12.

## 1.12 · macOS y Linux ARM64 / Intel-AMD

- Nuevo Universo de canales en Three.js dentro de Análisis de señal: frecuencias como planetas, inspector, selección de canal y visualización de la recepción.
- Transcripción en párrafos continuos o guion con marcas de tiempo de color; exportación en Markdown y texto con tiempos opcionales.
- Parakeet TDT v3 INT8 y Qwen3-ASR 0.6B INT8 como modelos de voz experimentales descargables, junto a los tamaños de Whisper.
- Separación de voces opcional para grabaciones, con etiquetas anónimas renombrables. El directo no utiliza esta separación.
- Distintivos DIRECTO y GRABACIÓN, datos de origen y modelo empleado.
- Limpieza del panel tras finalizar conservando la sesión y el audio pendiente.
- Cola local de audio, protección de reproducción en Linux y motores AVX2 para procesadores compatibles. Whisper con Metal se conserva en macOS.

Los modelos se descargan y activan desde Configuración. La separación de voces está desactivada por defecto y requiere sus modelos adicionales.

## 1.11 · Transcripciones e IA local

- Asistente lateral para transcribir el audio de la emisión y consultar el texto.
- Biblioteca de Transcripciones IA, chat sobre sesiones guardadas y exportación.
- Modelos locales de voz y texto descargables bajo demanda.
- Controles independientes para aplicar ajustes de imagen y ecualización.

## 1.10 · HDMI y controles de imagen

- Capturadoras HDMI USB en macOS y Linux ARM64 / Intel-AMD.
- Modos de imagen y un ajuste personal guardable; Estándar conserva la imagen original.
- Desentrelazado y ajustes de audio HDMI.

El historial de versiones anteriores está en [los datos de cambios de la aplicación](../assets/changelog.json). Las notas específicas de cada plataforma están en [Linux](../linux/release.json) y [macOS](../macos/release.json).

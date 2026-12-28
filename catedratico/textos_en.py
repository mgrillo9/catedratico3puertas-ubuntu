"""Los textos de la suite en inglés. La clave es el texto en español tal como está en el
código. Después de tocar algo: python3 herramientas/revisar_textos.py"""

EN = {
    # --- portada y ventana de la suite ---------------------------------------------------
    "Ésta es una app hecha con todo cariño y dedicación para nosotros, los amantes apasionados de los autos. "
    "Eso sí, recuerden que somos una minoría y no le brindamos la facturación necesaria a las automotrices. Así "
    "que si \"el fin justifica los medios\", por cada insulto que demos por un Prius, Cayenne, Luce, Ford Puma o "
    "Eclipse Cross, recordemos que esas 'cosas' financian los autos que nos gustan a nosotros.":
        "This app was made with love and dedication for us, the passionate car lovers. That said, remember we're a "
        "minority and we don't bring carmakers the revenue they need. So if \"the end justifies the means\", for "
        "every insult we throw at a Prius, Cayenne, Luce, Ford Puma or Eclipse Cross, let's remember that those "
        "'things' pay for the cars we do like.",
    "¿Qué puerta abrimos?": "Which door shall we open?",
    "Elegí un programa. También podés tocar 1, 2 o 3.": "Pick an app. You can also press 1, 2 or 3.",
    "Abrir {programa} ({numero})": "Open {programa} ({numero})",
    "El Auto del Día": "Car of the Day",
    "Mostrar un auto al azar de la colección": "Show a random car from the collection",
    "Otro auto": "Another car",
    "Sin conexión: va uno de los autos que vienen con la suite.":
        "No connection: here's one of the cars that come with the suite.",
    "Esa foto no se pudo abrir. Probá con otro auto.": "That photo couldn't be opened. Try another car.",
    "Contacto: @{usuario} en Instagram": "Contact: @{usuario} on Instagram",
    "Borra las patentes de los autos rellenando con el fondo, y retoca tus fotos.":
        "Erases license plates by filling them in with the background, and touches up your photos.",
    "Separa las fotos de autos del resto: mueve unas y manda las otras a la papelera.":
        "Sorts car photos from the rest: moves the cars and sends the others to the trash.",
    "Encuentra los archivos repetidos de tus copias de seguridad y libera espacio.":
        "Finds duplicate files left over from your backups and frees up space.",
    "{n} ({rapidos} rápidos y {lentos} de bajo consumo), {hilos} hilos":
        "{n} ({rapidos} performance and {lentos} efficiency), {hilos} threads",
    "{n}, {hilos} hilos": "{n}, {hilos} threads",
    "Procesador": "Processor",
    "Núcleos": "Cores",
    "Memoria": "Memory",
    "Tu equipo: lo que se detectó y cómo se aprovecha": "Your computer: what was detected and how it's used",
    "Tu equipo": "Your computer",
    "no se pudo identificar": "couldn't be identified",
    "no se pudo saber": "unknown",
    "Cómo se aprovecha": "How it's used",
    "foto a la vez": "photo at a time",
    "fotos a la vez": "photos at a time",
    "hilo": "thread",
    "hilos": "threads",
    "Se escanea solo cada vez que abrís la suite. La IA corre en el procesador: no usa la placa de video ni "
    "internet. Late, Nola compara varios archivos a la vez si la carpeta está en un SSD.":
        "Scanned automatically every time you open the suite. The AI runs on the processor: it doesn't use the "
        "graphics card or the internet. Late, Nola compares several files at once if the folder is on an SSD.",
    "Volver a la portada (Ctrl+0)": "Back to the cover (Ctrl+0)",
    "Trabajando: {que}": "Working: {que}",
    "No se pudo abrir {nombre}": "Couldn't open {nombre}",
    "Seguir trabajando": "Keep working",
    "Cerrar igual": "Close anyway",
    "Bueno": "OK",

    # --- compartidos por varios programas --------------------------------------------------
    "foto": "photo",
    "fotos": "photos",
    "archivo": "file",
    "archivos": "files",
    "Cancelar": "Cancel",
    "Detener": "Stop",
    "Orden": "Sort",
    "Por nombre": "By name",
    "Elegir carpeta…": "Choose folder…",
    "Elegí una carpeta para empezar.": "Choose a folder to get started.",
    "También podés arrastrar una carpeta a esta ventana.": "You can also drag a folder onto this window.",
    "Esperá a que termine": "Wait for it to finish",
    "Mandar a la papelera": "Send to trash",
    "Mandando a la papelera…": "Sending to the trash…",
    "no se pudo": "failed",
    "no se pudieron": "failed",
    "{hechas} de {total}": "{hechas} of {total}",
    " · faltan ~{tiempo}": " · ~{tiempo} left",
    "{programa} terminó": "{programa} is done",
    "Máximo": "Maximum",
    "Máximo esfuerzo": "Maximum effort",
    "Normal": "Normal",
    "Leve": "Light",

    # --- Chau Patente ------------------------------------------------------------------------
    "Arrastrá para tapar un área · click derecho sobre un área para quitarla.":
        "Drag to cover an area · right-click an area to remove it.",
    "Arrastrá para recortar · arrastrá dentro del recorte para moverlo · click derecho lo quita.":
        "Drag to crop · drag inside the crop to move it · right-click removes it.",
    "Mové los controles o elegí un filtro. «Usar en todas» copia luz y proporción.":
        "Move the sliders or pick a filter. “Apply to all” copies light and aspect ratio.",
    "El tamaño y el formato se aplican a todo lo que guardes.": "Size and format apply to everything you save.",
    "Al guardar": "When saving",
    "Guardar copias": "Save copies",
    "Sobrescribir originales": "Overwrite originals",
    "Elegir entre hacer copias o sobrescribir, y en qué carpeta": "Choose between copies or overwriting, and which folder",
    "Hacer copias en una carpeta nueva": "Make copies in a new folder",
    "Sobrescribir las fotos originales": "Overwrite the original photos",
    "Elegir otra carpeta…": "Choose another folder…",
    "Volver a la carpeta de siempre": "Go back to the usual folder",
    "Los originales van a la papelera, por si te arrepentís. Los HEIC no se pueden sobrescribir: se guardan como copia.":
        "The originals go to the trash, in case you change your mind. HEIC files can't be overwritten: they're saved as "
        "copies.",
    "Al sobrescribir, cada foto conserva su formato.": "When overwriting, each photo keeps its format.",
    "¿Sobrescribir {fotos}?": "Overwrite {fotos}?",
    "foto original": "original photo",
    "fotos originales": "original photos",
    "Las fotos con cambios reemplazan a las originales, que van a la papelera.":
        "Photos with changes replace the originals, which go to the trash.",
    "Se guardan sin los datos de cámara (fecha, modelo). Para conservarlos, activalo en la pestaña «Formato».":
        "They're saved without camera data (date, model). To keep it, turn it on in the “Format” tab.",
    "Sobrescribir": "Overwrite",
    "✓ original reemplazado": "✓ original replaced",
    "Original reemplazado. El anterior está en la papelera.": "Original replaced. The previous one is in the trash.",
    "Esta foto no tiene cambios: el original queda como está.": "This photo has no changes: the original stays as it is.",
    "Sin cambios, quedaron como estaban: {n}.": "No changes, left as they were: {n}.",
    "reemplazar las fotos originales, que van a la papelera": "replace the original photos, which go to the trash",
    "Procesando {fotos} de «{carpeta}» en modo {modo}": "Processing {fotos} from “{carpeta}” in {modo} mode",
    " (se saltearon {n} ya tapadas)": " (skipped {n} already done)",
    ". Podés minimizar la ventana o pasar a otro programa: te aviso al terminar.":
        ". You can minimize the window or switch to another app: you'll be notified when it's done.",
    "Rendimiento «{perfil}»: {fotos} foto(s) a la vez × {hilos} hilo(s)":
        "Performance “{perfil}”: {fotos} photo(s) at a time × {hilos} thread(s)",
    "Rendimiento «{perfil}»: {fotos}, {hilos} cada una. La foto en curso termina con el perfil anterior.":
        "Performance “{perfil}”: {fotos}, {hilos} each. The current photo finishes with the previous setting.",
    "Rendimiento del trabajo en segundo plano": "Performance of background work",
    "Rendimiento": "Performance",
    "Listo en {tiempo}.": "Done in {tiempo}.",
    "Listo: {fotos} en {tiempo}.": "Done: {fotos} in {tiempo}.",
    "foto guardada": "photo saved",
    "fotos guardadas": "photos saved",
    "Patentes": "Plates",
    "patente": "plate",
    "patentes": "plates",
    "Recorte": "Crop",
    "Luz": "Light",
    "Abrí fotos para revisarlas, o elegí «Procesar carpeta…» para dejarla trabajando sola.":
        "Open photos to review them, or choose “Process folder…” to let it work on its own.",
    "Abrir fotos…": "Open photos…",
    "Revisar fotos una por una (Ctrl+O)": "Review photos one by one (Ctrl+O)",
    "Procesar carpeta…": "Process folder…",
    "Tapa y guarda todas las fotos de una carpeta y sus subcarpetas, en segundo plano":
        "Covers and saves every photo in a folder and its subfolders, in the background",
    "Guardar todas": "Save all",
    "Guardar esta": "Save this one",
    "Vacía la cola; lo ya guardado queda guardado": "Clears the queue; whatever was saved stays saved",
    "Cómo tapar": "How to cover",
    "Relleno IA (invisible)": "AI fill (invisible)",
    "Relleno suave": "Soft fill",
    "Desenfoque": "Blur",
    "Pixelado": "Pixelate",
    "Rectángulo negro": "Black box",
    "«Relleno IA» reconstruye el paragolpes alrededor: la patente desaparece. Tarda unos segundos por patente y se "
    "calcula en segundo plano; mientras tanto se ve un desenfoque provisorio.":
        "“AI fill” rebuilds the bumper around it: the plate disappears. It takes a few seconds per plate and runs in "
        "the background; meanwhile you'll see a temporary blur.",
    "Arrastrá sobre la foto para tapar un área que no se detectó. Click derecho sobre un área para quitarla (por "
    "ejemplo, si marcó un cartel con letras).\n\nEn esta pestaña la foto se ve sin girar ni recortar.":
        "Drag on the photo to cover an area that wasn't detected. Right-click an area to remove it (for example, if "
        "it picked up a sign).\n\nIn this tab the photo is shown without rotation or cropping.",
    "Girar": "Rotate",
    "Girar a la izquierda": "Rotate left",
    "Girar a la derecha": "Rotate right",
    "Espejo horizontal": "Flip horizontally",
    "Enderezar": "Straighten",
    "Enderezar automáticamente": "Straighten automatically",
    "enderezar automáticamente": "straighten automatically",
    "Busca postes, columnas y aristas verticales y nivela la foto":
        "Looks for poles, columns and vertical edges and levels the photo",
    "Proporción": "Aspect ratio",
    "Quitar recorte": "Remove crop",
    "Arrastrá sobre la foto para elegir el recorte; arrastrá dentro del recorte para moverlo. «Rellenar» agranda el "
    "lienzo hasta la proporción sin cortar el auto.":
        "Drag on the photo to choose the crop; drag inside it to move it. “Fill” extends the canvas to the aspect "
        "ratio without cutting the car.",
    "Libre": "Free",
    "Original": "Original",
    "9:16 (historias)": "9:16 (stories)",
    "Recortar": "Crop",
    "Rellenar con fondo difuminado": "Fill with blurred background",
    "Rellenar con negro": "Fill with black",
    "Rellenar con blanco": "Fill with white",
    "Filtros": "Filters",
    "Auto": "Auto",
    "Ajuste automático según el histograma de esta foto": "Automatic adjustment based on this photo's histogram",
    "Vívido": "Vivid",
    "Spotter": "Spotter",
    "Contraluz": "Backlight",
    "Nublado": "Cloudy",
    "Atardecer": "Sunset",
    "Película": "Film",
    "Dramático": "Dramatic",
    "Frío": "Cool",
    "B/N": "B&W",
    "Ajustes": "Adjustments",
    "Exposición": "Exposure",
    "Contraste": "Contrast",
    "Luces": "Highlights",
    "Sombras": "Shadows",
    "Desvanecer": "Fade",
    "Saturación": "Saturation",
    "Intensidad": "Vibrance",
    "Temperatura": "Temperature",
    "Matiz": "Tint",
    "Claridad": "Clarity",
    "Nitidez": "Sharpness",
    "Viñeta": "Vignette",
    "Restablecer": "Reset",
    "Usar en todas": "Apply to all",
    "Copia la luz y la proporción a las fotos sin guardar y a las próximas que abras o proceses":
        "Copies light and aspect ratio to the unsaved photos and to the next ones you open or process",
    "Luz y proporción «{proporcion}» aplicadas a las fotos sin guardar ({n}) y a las próximas.":
        "Light and “{proporcion}” aspect ratio applied to the unsaved photos ({n}) and to the next ones.",
    "Tamaño": "Size",
    "1080 px (lado largo)": "1080 px (long side)",
    "Personalizado": "Custom",
    "Lado largo en píxeles": "Long side in pixels",
    "Permitir agrandar fotos más chicas": "Allow enlarging smaller photos",
    "Formato": "Format",
    "Calidad": "Quality",
    "Conservar datos de cámara (nunca la ubicación GPS)": "Keep camera data (never the GPS location)",
    "Junto a cada foto": "Next to each photo",
    "Al analizar fotos nuevas": "When analyzing new photos",
    "Recomendado solo si sacás fotos con postes o edificios de fondo; si no encuentra verticales claras, no toca la "
    "foto.":
        "Only recommended if you shoot with poles or buildings in the background; if it can't find clear verticals, it "
        "leaves the photo alone.",
    "Todo en «{carpeta}» (se replican las subcarpetas)": "Everything in “{carpeta}” (subfolders are replicated)",
    "Subcarpeta «{carpeta}» junto a cada foto": "“{carpeta}” subfolder next to each photo",
    "Carpeta de salida": "Output folder",
    "Elegí fotos para revisar": "Choose photos to review",
    "Elegí la carpeta a procesar": "Choose the folder to process",
    "Imágenes": "Images",
    "en cola…": "queued…",
    "sin analizar": "not analyzed",
    "sin patentes": "no plates",
    " · rellenando…": " · filling…",
    "✓ guardada · ": "✓ saved · ",
    "No se pudo abrir: {error}": "Couldn't open: {error}",
    "No se encontró el modelo de IA: se usará el relleno suave.": "AI model not found: soft fill will be used.",
    "No se pudo leer el HEIC ({motivo}). ¿Están instalados heif-gdk-pixbuf y libheif-plugin-libde265?":
        "Couldn't read the HEIC file ({motivo}). Are heif-gdk-pixbuf and libheif-plugin-libde265 installed?",
    "Chau Patente está procesando fotos": "Chau Patente is processing photos",
    "Buscando patentes…": "Looking for plates…",
    "Rellenando con IA… (el recuadro punteado se reemplaza solo)":
        "Filling with AI… (the dashed box will be replaced on its own)",
    "Buscando líneas verticales…": "Looking for vertical lines…",
    "Enderezada {grados:+.1f}°.": "Straightened {grados:+.1f}°.",
    "No encontré líneas verticales claras: la dejo como está.": "No clear vertical lines found: left as it is.",
    "Guardada en {donde}": "Saved to {donde}",
    "Guardando…": "Saving…",
    "Guardando {fotos}…": "Saving {fotos}…",
    "No hay fotos nuevas para guardar.": "There are no new photos to save.",
    "No hay fotos en «{carpeta}».": "There are no photos in “{carpeta}”.",
    "Esperá a que termine de buscar patentes en esta foto.": "Wait until it finishes looking for plates in this photo.",
    "Detenido: se cancelaron {n} trabajos. Seleccioná una foto para analizarla.":
        "Stopped: {n} jobs cancelled. Select a photo to analyze it.",
    "Todavía se están procesando fotos": "Photos are still being processed",
    "Quedan {n}. Si cerrás se detiene; lo ya guardado queda guardado.":
        "{n} left. Closing stops the work; whatever was saved stays saved.",
    "No hay fotos para procesar.": "There are no photos to process.",
    "Tapa las patentes de autos en fotos.": "Covers car license plates in photos.",
    "fotos o carpetas": "photos or folders",
    "procesar sin abrir la ventana": "process without opening the window",
    "incluir subcarpetas (modo --auto)": "include subfolders (--auto mode)",
    "filtro de luz": "light filter",
    "recortar o rellenar a la proporción": "crop or fill to the aspect ratio",
    "carpeta de salida (por defecto: <carpeta>/{nombre})": "output folder (default: <folder>/{nombre})",
    "--auto necesita al menos una foto o carpeta": "--auto needs at least one photo or folder",

    # --- Filtrando La Voiture -------------------------------------------------------------------
    "Dudosas primero": "Doubtful first",
    "«Dudosas primero» pone arriba las fotos en las que la IA está menos segura":
        "“Doubtful first” puts the photos the AI is least sure about at the top",
    "Lo más rápido posible: {fotos}, una por núcleo rápido.": "As fast as possible: {fotos}, one per fast core.",
    "{fotos}, y lo que uses al lado siempre tiene prioridad.": "{fotos}, and whatever else you're using always comes first.",
    "Casi no se nota ni en el ventilador: {fotos}, prioridad mínima y pausas.":
        "You'll barely notice it, fan included: {fotos}, lowest priority and pauses.",
    "Elegir la carpeta con las fotos (Ctrl+O)": "Choose the folder with the photos (Ctrl+O)",
    "Elegí la carpeta con las fotos": "Choose the folder with the photos",
    "Elegí una carpeta con fotos": "Choose a folder with photos",
    "La IA separa las fotos de autos (por fuera, por dentro, motor, ruedas…) del resto.\nDespués elegís adónde mover "
    "las de autos y, si querés, mandás el resto a la papelera.\nAntes de hacer nada podés revisar y corregir cada foto.":
        "The AI sorts car photos (exterior, interior, engine, wheels…) from the rest.\nThen you choose where to move the "
        "cars and, if you like, send the rest to the trash.\nBefore anything happens you can review and correct every photo.",
    "Opciones": "Options",
    "Incluir subcarpetas": "Include subfolders",
    "Llevar junto a cada foto los archivos con su mismo nombre\n(RAW, .xmp, videos de Live Photos)":
        "Move files with the same name along with each photo\n(RAW, .xmp, Live Photos videos)",
    "Los cambios se aplican al volver a abrir la carpeta.": "Changes apply when you reopen the folder.",
    "Esfuerzo": "Effort",
    "Esfuerzo «{perfil}»: se aplica desde la próxima foto.": "Effort “{perfil}”: applies from the next photo on.",
    "Sensibilidad": "Sensitivity",
    "solo las claras": "only clear ones",
    "también dudosas": "doubtful ones too",
    "Más alta: también cuenta como auto las fotos dudosas.\nMás baja: solo las que son claramente de autos.\nLas que "
    "elegiste a mano no cambian.":
        "Higher: doubtful photos count as cars too.\nLower: only the ones that are clearly cars.\nThe ones you chose by "
        "hand don't change.",
    "Volver a la sensibilidad normal": "Back to normal sensitivity",
    "Doble click o «Pasar»: cambiar de columna · Ctrl/Shift o arrastrar: elegir varias":
        "Double-click or “Move”: switch column · Ctrl/Shift or drag: select several",
    "Click: elegir una foto\nCtrl+click: sumar o quitar fotos · Shift+click: elegir un tramo\nArrastrar sobre la "
    "grilla: elegir con un recuadro · Ctrl+A: todas las de la columna\nDoble click, Enter o el botón «Pasar» de la "
    "columna: pasarlas a la otra columna\nClick derecho: abrir la foto":
        "Click: select a photo\nCtrl+click: add or remove photos · Shift+click: select a range\nDrag over the grid: "
        "select with a box · Ctrl+A: everything in the column\nDouble-click, Enter or the column's “Move” button: move "
        "them to the other column\nRight-click: open the photo",
    "Deja de analizar; lo que falta queda como está": "Stops analyzing; whatever is left stays as it is",
    "Abrir carpeta de destino": "Open destination folder",
    "Pasa las fotos seleccionadas a la otra columna\n(también con doble click o Enter)":
        "Moves the selected photos to the other column\n(double-click or Enter also work)",
    "Pasar {n} al resto →": "Move {n} to the rest →",
    "Pasar al resto →": "Move to the rest →",
    "← Pasar {n} a autos": "← Move {n} to cars",
    "← Pasar a autos": "← Move to cars",
    "Autos: se mueven ({n})": "Cars: to be moved ({n})",
    "El resto: a la papelera ({n})": "The rest: to the trash ({n})",
    "Mover {fotos} a…": "Move {fotos} to…",
    "Mandar {fotos} a la papelera…": "Send {fotos} to the trash…",
    "No queda ninguna": "None left",
    "Nada para la papelera": "Nothing for the trash",
    "elegida a mano": "chosen by hand",
    "auto {pct}%": "car {pct}%",
    "La IA dice: {pct}% auto (se parece a «{frase}»)": "The AI says: {pct}% car (looks like “{frase}”)",
    "Va junto con: ": "Goes along with: ",
    "Doble click: pasar a la otra columna · Click derecho: abrir": "Double-click: move to the other column · Right-click: open",
    "Buscando fotos…": "Looking for photos…",
    "Analizando…": "Analyzing…",
    "Analizando {hechas} de {total}": "Analyzing {hechas} of {total}",
    "Analizando {fotos} con esfuerzo «{perfil}»…": "Analyzing {fotos} with “{perfil}” effort…",
    "Terminando las fotos en curso…": "Finishing the photos in progress…",
    "{programa} está analizando fotos": "{programa} is analyzing photos",
    "{programa} está moviendo archivos": "{programa} is moving files",
    "No hay fotos en esta carpeta ni en sus subcarpetas.": "There are no photos in this folder or its subfolders.",
    "No hay fotos en esta carpeta. ¿Probaste con «Incluir subcarpetas»?":
        "There are no photos in this folder. Have you tried “Include subfolders”?",
    "Listo en {tiempo}: {fotos} de autos y {resto} del resto.": "Done in {tiempo}: {fotos} of cars and {resto} of the rest.",
    "{autos} de autos, {resto} del resto. Revisá las columnas antes de seguir.":
        "{autos} of cars, {resto} of the rest. Check both columns before going on.",
    "{autos} de autos, {resto} del resto. Revisalas antes de mover.":
        "{autos} of cars, {resto} of the rest. Check them before moving.",
    "Detenido: {fotos} sin analizar y no se tocan. {autos} de autos, {resto} del resto.":
        "Stopped: {fotos} unanalyzed and won't be touched. {autos} of cars, {resto} of the rest.",
    "foto quedó": "photo was left",
    "fotos quedaron": "photos were left",
    "⚠ {fotos} (no se tocan)": "⚠ {fotos} (they won't be touched)",
    "foto no se pudo leer": "photo couldn't be read",
    "fotos no se pudieron leer": "photos couldn't be read",
    "{archivos} que no son fotos quedan como están": "{archivos} that aren't photos stay as they are",
    " Revisá las columnas antes de seguir.": " Check both columns before going on.",
    "⚠ {error}. Reinstalá el paquete catedratico-3-puertas.": "⚠ {error}. Reinstall the catedratico-3-puertas package.",
    "No se encontró el modelo {archivo}": "Model {archivo} not found",
    "¿Adónde movemos las fotos de autos?": "Where should the car photos go?",
    "Mover acá": "Move here",
    "Esa es la misma carpeta donde ya están las fotos: elegí otra.":
        "That's the folder the photos are already in: choose another one.",
    "¿Mandar {fotos} a la papelera?": "Send {fotos} to the trash?",
    "Son las {n} de la columna derecha ({peso})": "These are the {n} in the right column ({peso})",
    ", más {archivos} con su mismo nombre (RAW, .xmp…)": ", plus {archivos} with the same name (RAW, .xmp…)",
    ".\nSe pueden recuperar desde la Papelera mientras no la vacíes.":
        ".\nYou can restore them from the Trash until you empty it.",
    "Moviendo…": "Moving…",
    "Moviendo: {i} de {n}": "Moving: {i} of {n}",
    "A la papelera: {i} de {n}": "To the trash: {i} of {n}",
    "{fotos} a {carpeta}.": "{fotos} to {carpeta}.",
    "foto movida": "photo moved",
    "fotos movidas": "photos moved",
    "{fotos} en la papelera (se pueden recuperar desde ahí).": "{fotos} in the trash (you can restore them from there).",
    " ⚠ {cuantas}{motivo}: quedan en la columna.": " ⚠ {cuantas}{motivo}: still in the column.",
    " Ya no quedan fotos por ordenar.": " There are no photos left to sort.",
    "Se están moviendo archivos o mandando a la papelera; si se corta a la mitad podría quedar una copia sin terminar.":
        "Files are being moved or sent to the trash; stopping halfway could leave an unfinished copy.",
    "Todavía se están analizando fotos": "Photos are still being analyzed",
    "Faltan {n}. No se movió ni se borró nada todavía.": "{n} left. Nothing has been moved or deleted yet.",
    "No hay fotos.": "There are no photos.",
    "{n} fotos · esfuerzo «{perfil}»: {fotos} a la vez × {hilos} hilo(s)":
        "{n} photos · “{perfil}” effort: {fotos} at a time × {hilos} thread(s)",
    "{autos} de autos, {resto} del resto, {ignorados} archivos ignorados. {tiempo} ({ritmo:.1f} fotos/s).":
        "{autos} of cars, {resto} of the rest, {ignorados} files ignored. {tiempo} ({ritmo:.1f} photos/s).",
    "AUTO ": "CAR  ",
    "resto": "rest ",
    "Separa las fotos de autos del resto.": "Sorts car photos from the rest.",
    "carpeta a abrir": "folder to open",
    "solo mostrar qué es auto y qué no, en la terminal": "only show what is a car and what isn't, in the terminal",
    "incluir subcarpetas (con --listar)": "include subfolders (with --listar)",
    "0-1 (con --listar)": "0-1 (with --listar)",

    # --- Late, Nola --------------------------------------------------------------------------------
    "Más copias primero": "Most copies first",
    "Más espacio primero": "Most space first",
    "Elegir la carpeta donde buscar (Ctrl+O)": "Choose the folder to search (Ctrl+O)",
    "¿Dónde busco archivos repetidos?": "Where should I look for duplicate files?",
    "¿Qué archivos están repetidos?": "Which files are duplicated?",
    "Elegí una carpeta y se buscan, en ella y en todas sus subcarpetas, los archivos\nque se llaman igual. Para cada "
    "uno vas a ver dónde está cada copia y si son\nidénticas o versiones distintas. Si querés, después mandás a la "
    "papelera las copias\nque sobran, por ejemplo las sueltas que ya ordenaste en subcarpetas.\nSiempre queda al menos "
    "una de cada contenido.":
        "Choose a folder to look for files with the same name, in it and in all of its\nsubfolders. For each one you'll "
        "see where every copy is and whether they are\nidentical or different versions. Then, if you like, you can send "
        "the extra copies\nto the trash, such as loose ones you've already sorted into subfolders.\nAt least one of each "
        "content is always kept.",
    "Buscar por nombre…": "Search by name…",
    "Tildada: va a la papelera · Doble click: abrir · Click derecho: mostrar en su carpeta":
        "Checked: goes to the trash · Double-click: open · Right-click: show in folder",
    "A la papelera:": "To the trash:",
    "Solo las sueltas de arriba": "Only the loose ones on top",
    "Todas menos una": "All but one",
    "Van a la papelera las copias que están sueltas directamente en la carpeta elegida, si hay otra igual en alguna "
    "subcarpeta.\nLas de subcarpetas no se tocan: ahí ya están ordenadas por categoría (aunque estén en más de una).":
        "Copies sitting loose directly in the chosen folder go to the trash if there's an identical one in a subfolder.\n"
        "The ones in subfolders aren't touched: they're already sorted by category (even if they're in more than one).",
    "De cada contenido queda una sola copia: la de la carpeta preferida; si no, la de ruta más corta y, si empatan, la "
    "más antigua.":
        "Only one copy of each content is kept: the one in the preferred folder; otherwise, the one with the shortest "
        "path and, if tied, the oldest.",
    "Volver a marcar": "Mark again",
    "Tilda de nuevo según el criterio elegido (deshace los cambios a mano)":
        "Checks them again following the chosen rule (undoes manual changes)",
    "Desmarcar todas": "Uncheck all",
    "Preferir una carpeta…": "Prefer a folder…",
    "De cada archivo se conserva la copia que esté en esa carpeta.\nSi no hay ninguna ahí: la de ruta más corta y, si "
    "empatan, la más antigua.":
        "For each file, the copy in that folder is kept.\nIf there's none there: the one with the shortest path and, if "
        "tied, the oldest.",
    "Volver a la regla automática": "Back to the automatic rule",
    "¿De qué carpeta se conservan las copias?": "Which folder's copies should be kept?",
    "Conservar estas": "Keep these",
    "Se conservan: ": "Keeping: ",
    "Mandar a la papelera…": "Send to trash…",
    "Mandar {copias} a la papelera… ({peso})": "Send {copias} to the trash… ({peso})",
    "copia": "copy",
    "copias": "copies",
    "copia tildada": "copy checked",
    "copias tildadas": "copies checked",
    "Todas las copias tienen exactamente el mismo contenido.": "All copies have exactly the same content.",
    "Se llaman igual pero cada una tiene un contenido distinto.": "They share a name but each has different content.",
    "Algunas copias son iguales entre sí: la letra indica cuáles.": "Some copies match each other: the letter shows which.",
    "Comparando el contenido de las copias…": "Comparing the copies' content…",
    "\nLas copias idénticas de más ocupan {peso}.": "\nExtra identical copies take up {peso}.",
    "Tildada: va a la papelera": "Checked: goes to the trash",
    "Tiene un contenido que no se repite: no se puede mandar a la papelera":
        "Its content isn't duplicated: it can't be sent to the trash",
    "(suelta, arriba)": "(loose, on top)",
    "no se pudo leer": "couldn't be read",
    "versión {letra}": "version {letra}",
    "a la papelera": "to the trash",
    "se conserva": "kept",
    "{n} copias · comparando…": "{n} copies · comparing…",
    "{n} copias idénticas": "{n} identical copies",
    "{n} archivos distintos": "{n} different files",
    "{n} copias · {versiones} versiones distintas": "{n} copies · {versiones} different versions",
    " · {n} a la papelera": " · {n} to the trash",
    "De cada contenido tiene que quedar al menos una copia: para tirar esta, primero destildá otra igual.":
        "At least one copy of each content has to stay: to trash this one, uncheck an identical one first.",
    "{copias}: las sueltas de arriba que también están en una subcarpeta. Las de subcarpetas se conservan todas.":
        "{copias}: the loose ones on top that are also in a subfolder. All copies in subfolders are kept.",
    "{copias}: de cada contenido queda una sola copia.": "{copias}: only one copy of each content is kept.",
    "No hay nada marcado para la papelera.": "Nothing is marked for the trash.",
    "Se conservan primero las copias de «{carpeta}»; se volvieron a marcar todas.":
        "Copies in “{carpeta}” are kept first; everything was marked again.",
    "Se conserva la copia de ruta más corta (y, si empatan, la más antigua).":
        "The copy with the shortest path is kept (and, if tied, the oldest).",
    "¿Mandar {copias} a la papelera?": "Send {copias} to the trash?",
    "Son copias idénticas de más de {archivos}: de cada contenido queda al menos una copia. Se liberan {peso}.\nSe "
    "pueden recuperar desde la Papelera mientras no la vacíes.":
        "These are extra identical copies of {archivos}: at least one copy of each content is kept. It frees {peso}.\n"
        "You can restore them from the Trash until you empty it.",
    "{copias} en la papelera (se liberaron cerca de {peso}; se pueden recuperar desde ahí).":
        "{copias} in the trash (about {peso} freed; you can restore them from there).",
    "Se están mandando copias a la papelera.": "Copies are being sent to the trash.",
    "Buscando…": "Searching…",
    "Buscando archivos con el mismo nombre…": "Looking for files with the same name…",
    "No hay archivos con el mismo nombre\nentre los {total} de esta carpeta y sus subcarpetas.":
        "No files share a name\namong the {total} in this folder and its subfolders.",
    "Ya no quedan archivos con el mismo nombre.": "There are no files with the same name left.",
    "nombre repetido": "duplicate name",
    "nombres repetidos": "duplicate names",
    "{nombres} en {archivos} archivos. Comparando contenidos: {hechos} de {total}…":
        "{nombres} in {archivos} files. Comparing contents: {hechos} of {total}…",
    "{nombres} en {archivos} archivos (de {total} revisados) · {iguales} con todas las copias idénticas · las copias "
    "idénticas de más ocupan {peso}.":
        "{nombres} in {archivos} files ({total} checked) · {iguales} with all copies identical · extra identical copies "
        "take up {peso}.",
    "Listo: ningún nombre repetido entre {total} archivos.": "Done: no duplicate names among {total} files.",
    "{nombres} entre {total} archivos · copias idénticas de más: {peso} · {segundos:.1f} s":
        "{nombres} among {total} files · extra identical copies: {peso} · {segundos:.1f} s",
    " → papelera": " → trash",
    "no es una copia de más": "it isn't an extra copy",
    "cambió desde que se comparó; volvé a abrir la carpeta": "it changed since it was compared; reopen the folder",
    "no se encontró la copia que se conserva; no se tocó": "the copy to keep wasn't found; nothing was touched",
    "Muestra los archivos que se llaman igual dentro de una carpeta.": "Shows files with the same name inside a folder.",
    "carpeta a revisar": "folder to check",
    "solo listar en la terminal (no toca nada)": "only list in the terminal (touches nothing)",
    "qué copias marcar con --listar: «subcarpetas» (solo las sueltas de arriba) o «una» (todas menos una)":
        "which copies to mark with --listar: “subcarpetas” (only the loose ones on top) or “una” (all but one)",

    # --- papelera (Windows) ------------------------------------------------------------------------
    "la unidad {unidad} no tiene papelera; no se tocó": "drive {unidad} has no recycle bin; nothing was touched",
    "la ruta es demasiado larga para la papelera de Windows; no se tocó":
        "the path is too long for the Windows recycle bin; nothing was touched",
    "Windows no lo pudo mandar a la papelera (código {codigo})": "Windows couldn't send it to the recycle bin (code {codigo})",
}

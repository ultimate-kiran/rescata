# Guion del video demo — Rescata (3:30 a 4:00 min)

> Las bases piden un video que muestre **todos los casos de uso**.
> Graba la pantalla a 1080p con OBS o la Xbox Game Bar (Win+Alt+R) y sube el video a YouTube como «No listado».
> Antes de grabar, pulsa **Reiniciar demo**.
> Con el archivo `.env` (OPENAI_API_KEY) el badge debe decir «Motor: OpenAI (IA)».

| Tiempo | Pantalla | Narración (voz) |
|---|---|---|
| 0:00–0:25 | Diapositiva o foto de comida desperdiciada; luego el logo de Rescata | «En México se tiran millones de toneladas de comida al año, mientras miles de familias en Guadalajara no tienen qué comer. El problema no es la falta de voluntad: es la coordinación. La comida preparada dura horas, y coordinar por WhatsApp toma más.» |
| 0:25–0:45 | UI completa | «Rescata es un sistema multiagente, alineado al ODS 2 Hambre cero y al ODS 12. Un coordinador de IA dirige a seis agentes especialistas: Recepción, Inocuidad, Emparejamiento, Logística, Comunicación e Impacto.» |
| 0:45–1:30 | **CU1 a CU5.** Clic en el ejemplo 🍲 Restaurante → Enviar. Señalar cada tarjeta mientras aparece | «Un restaurante escribe como lo haría por WhatsApp. El Agente de Recepción convierte "4 charolas de arroz con pollo" en 12 kg de comida preparada con 5 horas de vida. Inocuidad confirma que es apta y que necesita cadena de frío. Emparejamiento puntúa a los receptores por necesidad, cercanía, capacidad y población vulnerable. Logística elige a Sofía, que lleva hielera, y verifica que llegue antes de que caduque. Comunicación avisa a todos e Impacto calcula las comidas y el CO₂ evitado.» |
| 1:30–1:45 | Mapa con la ruta y el resumen | «Aquí está la ruta: voluntario, donante y receptor.» |
| 1:45–2:25 | **CU2 rechazo + CU3 división.** Ejemplo 🍅 Frutería → Enviar | «Ahora una frutería del Mercado de Abastos con 680 kg. Las fresas ya vencieron: el Agente de Inocuidad las rechaza y nunca llegan a nadie. Como 680 kg superan la capacidad de un receptor pequeño, el agente decide dividir la donación.» Si aparece una tarjeta roja de error: «Miren: el agente intentó una asignación inválida, la regla lo bloqueó y el agente se corrigió solo. IA que decide, reglas que protegen.» |
| 2:25–2:45 | **CU5.** Pestaña Notificaciones | «Cada actor recibe un mensaje distinto: el donante un agradecimiento, el receptor un aviso y el voluntario su ruta.» |
| 2:45–3:10 | **CU6.** Pestaña Receptores → subir «Panadería y tortillas» de la Estancia Infantil a 100 %. Enviar el ejemplo 🥖 Panadería | «Los receptores actualizan lo que necesitan hoy. La estancia infantil pide pan… y el agente ya la toma en cuenta en el siguiente rescate.» |
| 3:10–3:25 | **CU8.** Pestaña Entregas → Confirmar entrega | «El voluntario confirma la entrega y el ciclo se cierra con trazabilidad.» |
| 3:25–3:40 | **CU7.** Los KPIs arriba | «El tablero muestra el impacto acumulado: kilos, comidas, CO₂e evitado y receptores beneficiados.» |
| 3:40–4:00 | README / diagrama de componentes | «Está construido con Python, FastAPI y la API de OpenAI. Las reglas críticas son deterministas y tienen pruebas, y hay un motor local de respaldo. Cuesta centavos por donación y puede pilotearse en un municipio en semanas. Rescata: que ningún alimento comestible termine en la basura.» |

## Consejos para ganar «Presentación»

- Ensayen una vez y graben de corrido. Corten los silencios en el editor de Clipchamp de Windows.
- Hagan zoom (Win + «+») sobre las tarjetas de los agentes cuando aparezcan.
- Que hablen los 3 integrantes: un tercio del video cada uno.
- Muestren una cifra fuerte al inicio y al final.

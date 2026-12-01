"""Build the Spanish explainer (explainer_es.html) from the English one: same visuals and timing logic,
Spanish on-screen text, subtitles, number/date formats and the Spanish voice-over (vo/es).
If vo/es/lines.json exists, speech lengths and word groups are taken from the Spanish voice.
usage: python3 explainer/make_es.py"""
import json, os, re
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.dirname(here)
s = open(os.path.join(here, 'explainer.html'), encoding='utf-8').read()

TEXT_ES = ["Llevar un restaurante es hacer diez trabajos a la vez.", "Llamadas. Mensajes. Pedidos. Turnos. Papeleo.",
  "Todo empieza con una web preciosa para tu restaurante.", "Tu web se conecta con Resev.it, la app que gestiona tu restaurante. Dos productos que funcionan como uno.",
  "Reservas, el chatbot, el asistente telefónico con IA y tus anuncios: todo llega a un solo lugar.", "Veamos qué significa eso para todos en tu restaurante.", "Tus clientes.",
  "Te encuentran por tus anuncios y reservan mesa en tu web en segundos.", "De madrugada, el chatbot responde a sus preguntas.",
  "Y cuando llaman, el asistente con IA contesta y toma la reserva.", "Cada reserva se confirma automáticamente, así que los no-shows caen casi a cero.", "Tu equipo.",
  "Cada camarero tiene su propia área en la app.", "Elige la mesa, toca las bebidas y los platos de tu carta con fotos, y las comandas salen impresas en cocina y en barra.",
  "Los turnos se planifican en segundos, el equipo ficha con un PIN y las bajas quedan cubiertas.", "Tú, el dueño.",
  "Facturación, clientes, costes de personal y ocupación. En directo, de un vistazo.", "Cada mensaje de WhatsApp, Instagram, email y teléfono llega a una sola bandeja.",
  "Y el panel de anuncios muestra exactamente lo que te traen tus campañas.", "Y hasta tu asesor fiscal.",
  "La IA escanea las facturas, cada cierre de caja está completo y las nóminas se ordenan solas.", "La contabilidad está lista, sin papeleo.",
  "Una web. Una app. Todo conectado.", "Resev.it. Tu restaurante. Una app."]

def sub(a, b, count=None):
    global s
    n = s.count(a)
    assert n, f'not found: {a[:70]}'
    if count is not None: assert n == count, f'{n}x (expected {count}): {a[:70]}'
    s = s.replace(a, b)

# --- text array, voice source, timing from the Spanish voice (when it exists)
s = re.sub(r'const TEXT = \[.*?\];\n', 'const TEXT = ' + json.dumps(TEXT_ES, ensure_ascii=False) + ';\n', s, flags=re.S)
sub("T.forEach((t, i) => (i === 2 || i === 3) ? vo(t, i - 2, 1.0, 'vo/b5') : vo(t, i, 1.0, 'vo/b4'));", "T.forEach((t, i) => vo(t, i, 1.0, 'vo/es'));")
lj = os.path.join(root, 'vo', 'es', 'lines.json')
if os.path.exists(lj):
    L = json.load(open(lj))
    sp = [round(l['speech'], 2) for l in L]
    # the scenes use these many word groups per line; missing ones are spread over the line by word position
    need = [1, 5, 2, 4, 4, 2, 1, 1, 2, 2, 2, 1, 1, 3, 3, 2, 5, 2, 1, 1, 3, 2, 3, 4]
    grp = []
    for i, l in enumerate(L):
        g = [round(a, 2) for a, b in l['groups']]
        if len(g) != need[i]:
            words = TEXT_ES[i].split(); cum = [0]
            for w in words: cum.append(cum[-1] + len(w) + 1)
            marks = [k for k, w in enumerate(words) if k == 0 or words[k - 1][-1] in '.,:?!']
            if len(marks) < need[i]: marks = [round(k * len(words) / need[i]) for k in range(need[i])]
            marks = marks[:need[i]]
            g = [round(l['speech'] * cum[k] / cum[-1], 2) for k in marks]
        grp.append(g)
    s = re.sub(r'const SPEECH = \[.*?\];', 'const SPEECH = ' + json.dumps(sp) + ';', s, flags=re.S)
    s = re.sub(r'const GROUPS = \[.*?\];', 'const GROUPS = ' + json.dumps(grp) + ';', s, flags=re.S)

# --- on-screen text
R = [
 ("<title>Resev.it Explainer 16:9</title>", "<title>Resev.it Explainer 16:9 ES</title>"),
 ("'Running a restaurant<br>means doing <span style=\"color:#F07A3F\">ten jobs</span> at once.'", "'Llevar un restaurante<br>es hacer <span style=\"color:#F07A3F\">diez trabajos</span> a la vez.'"),
 ("[['Calls.', 'bg-o', 'phone'], ['Messages.', 'bg-d', 'ms'], ['Orders.', 'bg-w', 'file'], ['Shifts.', 'bg-o', 'cal'], ['Paperwork.', 'bg-d', 'folder']]",
  "[['Llamadas.', 'bg-o', 'phone'], ['Mensajes.', 'bg-d', 'ms'], ['Pedidos.', 'bg-w', 'file'], ['Turnos.', 'bg-o', 'cal'], ['Papeleo.', 'bg-d', 'folder']]"),
 ("<span>Menu</span><span>Gallery</span><span>Contact</span>", "<span>Carta</span><span>Galería</span><span>Contacto</span>"),
 ("Book a table", "Reservar mesa"),
 ("CALPE · MEDITERRANEAN KITCHEN", "CALPE · COCINA MEDITERRÁNEA"),
 ("Fresh from the sea, straight to your table.", "Del mar a tu mesa, cada día."),
 (">Our menu<", ">Nuestra carta<"),
 ("['sangria', 'Sangria'], ['wine', 'Red wine']", "['sangria', 'Sangría'], ['wine', 'Vino tinto']"),
 ("'It all starts with<br>a <span style=\"color:#F07A3F\">beautiful website.</span>'", "'Todo empieza con<br>una <span style=\"color:#F07A3F\">web preciosa.</span>'"),
 (" Your website</div>", " Tu web</div>"),
 ("[['Reservations', '412', 'cal'], ['Inbox', '41 new', 'ms'], ['Revenue today', '€3,420', 'euro'], ['Shifts', '8 staff', 'clock']]",
  "[['Reservas', '412', 'cal'], ['Bandeja', '41 nuevos', 'ms'], ['Facturación hoy', '3.420 €', 'euro'], ['Turnos', '8 personas', 'clock']]"),
 (" Connected</div>", " Conectado</div>"),
 ("'Two products.<br><span style=\"color:#F07A3F\">Working as one.</span>'", "'Dos productos.<br><span style=\"color:#F07A3F\">Funcionan como uno.</span>'"),
 ("font-weight:900\">Website</div>", "font-weight:900\">Web</div>"),
 (">One app</div>", ">Una app</div>"),
 ("[['Booking tool', 'cal', 160], ['Chatbot', 'ms', 340], ['AI phone assistant', 'phone', 520], ['Ads', 'up', 700]]",
  "[['Reservas online', 'cal', 160], ['Chatbot', 'ms', 340], ['Asistente telefónico IA', 'phone', 520], ['Anuncios', 'up', 700]]"),
 ("'Everything flows into <span style=\"color:#F07A3F\">one place.</span>'", "'Todo llega a <span style=\"color:#F07A3F\">un solo lugar.</span>'"),
 ("[['Guests', 'user', '#F07A3F'], ['Team', 'users', '#34D07F'], ['Owner', 'grid', '#4F8BFF'], ['Tax advisor', 'file', '#F5C451']]",
  "[['Clientes', 'user', '#F07A3F'], ['Equipo', 'users', '#34D07F'], ['Dueño', 'grid', '#4F8BFF'], ['Asesor fiscal', 'file', '#F5C451']]"),
 ("font-size:190px;letter-spacing:-8px;", "font-size:170px;letter-spacing:-7px;"),
 ("chapter(1, 'Your guests.',", "chapter(1, 'Tus clientes.',"), ("chapter(2, 'Your team.',", "chapter(2, 'Tu equipo.',"),
 ("chapter(3, 'You, the owner.',", "chapter(3, 'Tú, el dueño.',"), ("chapter(4, 'Your tax advisor.',", "chapter(4, 'Tu asesor fiscal.',"),
 (">Sponsored<", ">Patrocinado<"),
 ("Weekend paella by the sea 🦐", "Paella del finde junto al mar 🦐"),
 ("[['Date', 'Sat, 5 Dec', 'f1'], ['Time', '8:00 PM', 'f2'], ['Guests', '4', 'f3']]", "[['Fecha', 'sáb, 5 dic', 'f1'], ['Hora', '20:00', 'f2'], ['Personas', '4', 'f3']]"),
 ("Confirm booking", "Confirmar reserva"), ("✓ Table booked", "✓ Mesa reservada"),
 ("'Late at night,<br>the <span style=\"color:#F07A3F\">chatbot</span><br>answers.'", "'De madrugada,<br>el <span style=\"color:#F07A3F\">chatbot</span><br>responde.'"),
 ("El Santo assistant", "Asistente El Santo"),
 ("Do you have vegan options?", "¿Tenéis opciones veganas?"),
 ("Yes! Our vegetable paella and patatas bravas are vegan. Shall I book you a table? 🌿", "¡Sí! La paella de verduras y las patatas bravas son veganas. ¿Te reservo una mesa? 🌿"),
 ("'When they call,<br>the <span style=\"color:#141416\">AI picks up.</span>'", "'Cuando llaman,<br><span style=\"color:#141416\">contesta la IA.</span>'"),
 ("Incoming call", "Llamada entrante"), ("AI assistant · live", "Asistente IA · en directo"),
 ("\"Table for 2 at 9 PM tonight? Done, see you later!\"", "«¿Mesa para 2 esta noche a las 21:00? Hecho, ¡hasta luego!»"),
 ("Reservation created · 2 guests · 9:00 PM", "Reserva creada · 2 personas · 21:00"),
 ("'Confirmed <span style=\"color:#F07A3F\">automatically.</span>'", "'Confirmado <span style=\"color:#F07A3F\">automáticamente.</span>'"),
 (">now</span>", ">ahora</span>"),
 ("✓ Your table is confirmed: Sat 5 Dec, 8:00 PM, 4 guests. See you soon!", "✓ Tu mesa está confirmada: sáb 5 dic, 20:00, 4 personas. ¡Hasta pronto!"),
 ("⏰ Reminder: tomorrow at 8:00 PM. Reply 1 to confirm.", "⏰ Recordatorio: mañana a las 20:00. Responde 1 para confirmar."),
 ("No-show rate", "Tasa de no-shows"),
 ("letter-spacing:-6px;color:#141416\">10%</div>", "letter-spacing:-6px;color:#141416\">10 %</div>"),
 ("$('#ns').textContent = (dn <= 0 ? '10' : v.toFixed(1)) + '%';", "$('#ns').textContent = (dn <= 0 ? '10' : v.toFixed(1).replace('.', ',')) + ' %';"),
 ("Good evening,", "Buenas noches,"), ("padding:8px 16px\">Staff</span>", "padding:8px 16px\">Personal</span>"),
 ("font-weight:900\">New order</span>", "font-weight:900\">Nuevo pedido</span>"),
 ("[['Open tables', '6'], ['My shift', '4:12'], ['Bills', '3'], ['Tips today', '€48']]", "[['Mesas abiertas', '6'], ['Mi turno', '4:12'], ['Cuentas', '3'], ['Propinas hoy', '48 €']]"),
 ("New order · Room 1", "Nuevo pedido · Sala 1"), ("Pick the table", "Elige la mesa"), ("'Free' : 'Seated'", "'Libre' : 'Ocupada'"),
 ("<div class=\"dp\">€${p}</div>", "<div class=\"dp\">${p.replace('.', ',')} €</div>"),
 ("font-weight:900\">Table 4</div>", "font-weight:900\">Mesa 4</div>"),
 ("['Drinks', 'Food', 'Desserts']", "['Bebidas', 'Comida', 'Postres']"),
 ("card('sangria', 'Sangria, jug',", "card('sangria', 'Sangría, jarra',"),
 ("Send · 3 items", "Enviar · 3 productos"), ("✓ Sent to kitchen & bar", "✓ Enviado a cocina y barra"),
 ("'Every waiter has<br><span style=\"color:#F07A3F\">their own app.</span>'", "'Cada camarero tiene<br><span style=\"color:#F07A3F\">su propia app.</span>'"),
 ("'Tickets print in the<br><span style=\"color:#F07A3F\">kitchen & bar.</span>'", "'Las comandas salen en<br><span style=\"color:#F07A3F\">cocina y barra.</span>'"),
 ("<b>KITCHEN</b>Table 4 · Lucia", "<b>COCINA</b>Mesa 4 · Lucia"), ("<b>BAR</b>Table 4 · Lucia · 20:41<hr>1x Sangria, jug", "<b>BARRA</b>Mesa 4 · Lucia · 20:41<hr>1x Sangría, jarra"),
 ("class=\"lab\">Kitchen</div>", "class=\"lab\">Cocina</div>"), ("class=\"lab\">Bar</div>", "class=\"lab\">Barra</div>"),
 ("Shift planner · Week 49", "Turnos · Semana 49"), ("['', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri']", "['', 'Lun', 'Mar', 'Mié', 'Jue', 'Vie']"),
 (">Time clock</div>", ">Fichaje</div>"), (">Sick notes</div>", ">Bajas</div>"), ("Sofia · Thu, 17–1", "Sofia · jue, 17–1"),
 (" Sick today</div>", " De baja hoy</div>"), ("✓ Daniel takes over", "✓ Daniel la cubre"), ("✓ Max · working since 0:00 h", "✓ Max · trabajando desde 0:00 h"),
 ("'Shifts, time clock, <span style=\"color:#F07A3F\">sick days.</span>'", "'Turnos, fichaje y <span style=\"color:#F07A3F\">bajas.</span>'"),
 ("'Live, <span style=\"color:#F07A3F\">at a glance.</span>'", "'En directo, <span style=\"color:#F07A3F\">de un vistazo.</span>'"),
 ("[['Revenue today', 3420, '€', '', 'euro'], ['Guests today', 118, '', '', 'user'], ['Staff costs', 812, '€', '', 'users'], ['Occupancy', 86, '', '%', 'grid']]",
  "[['Facturación hoy', 3420, '', ' €', 'euro'], ['Clientes hoy', 118, '', '', 'user'], ['Costes de personal', 812, '', ' €', 'users'], ['Ocupación', 86, '', ' %', 'grid']]"),
 ("count($('#kv' + i, k), t + .1, .7, 0, v, { pre, suf });", "count($('#kv' + i, k), t + .1, .7, 0, v, { pre, suf, loc: 'de-DE' });"),
 ("background:#34D07F\"></i> Live</div>", "background:#34D07F\"></i> En directo</div>"),
 ("<span>Guests · November</span><span style=\"color:#9A9AA3\">2,310 total · 412 reservations</span>", "<span>Clientes · noviembre</span><span style=\"color:#9A9AA3\">2.310 en total · 412 reservas</span>"),
 ("'Every message,<br><span style=\"color:#F07A3F\">one inbox.</span>', 110, 160, 92,", "'Cada mensaje,<br><span style=\"color:#F07A3F\">una sola<br>bandeja.</span>', 110, 160, 84,"),
 ("font-weight:900\">Inbox</span>", "font-weight:900\">Bandeja</span>"), ("all channels · 41 new", "todos los canales · 41 nuevos"),
 ("'Meyer family', 'Hi, table for 4 on Saturday 8 PM?'", "'Familia Meyer', 'Hola, ¿mesa para 4 el sábado a las 20:00?'"),
 ("Group dinner for 12 next Friday", "Cena de grupo para 12 el viernes"), ("Is the terrace open tonight?", "¿Está abierta la terraza esta noche?"),
 ("Answered by AI · 2 guests", "Atendida por IA · 2 personas"), ("['phone', 'Phone']", "['phone', 'Teléfono']"),
 ("'The <span style=\"color:#F07A3F\">ads dashboard</span> shows what your campaigns bring in.'", "'El <span style=\"color:#F07A3F\">panel de anuncios</span> muestra lo que te traen tus campañas.'"),
 (" Ads · November<", " Anuncios · noviembre<"), ("102 bookings from ads", "102 reservas desde anuncios"),
 ("['ig', 'Instagram · Weekend paella', '18,400', '1,260', 64], ['mail', 'Google · Restaurant in Calpe', '9,800', '740', 38]",
  "['ig', 'Instagram · Paella del finde', '18.400', '1.260', 64], ['mail', 'Google · Restaurante en Calpe', '9.800', '740', 38]"),
 ("font-size:20px\">Reach</span>", "font-size:20px\">Alcance</span>"), ("font-size:20px\">Clicks</span>", "font-size:20px\">Clics</span>"),
 ("font-size:20px\">Bookings</span>", "font-size:20px\">Reservas</span>"),
 (" Invoice scanned</div>", " Factura escaneada</div>"),
 ("27 Nov 2026<br>Tomatoes, olive oil, fish…<br><b style=\"font-size:34px\">€1,284.50</b>", "27 nov 2026<br>Tomates, aceite, pescado…<br><b style=\"font-size:34px\">1.284,50 €</b>"),
 ("✓ Supplier · date · total read by AI", "✓ Proveedor, fecha y total leídos por IA"),
 ("Daily closings · Nov", "Cierres de caja · nov"), ("✓ All 30 days closed", "✓ Los 30 días cerrados"), ("Payslips · November", "Nóminas · noviembre"),
 ("'Ready for your <span style=\"color:#F07A3F\">tax advisor.</span>'", "'Listo para tu <span style=\"color:#F07A3F\">asesor fiscal.</span>'"),
 ("Ready for the accountant", "Listo para la gestoría"),
 ("'The books are ready.<br><span style=\"color:#F07A3F\">No paperwork.</span>'", "'La contabilidad, lista.<br><span style=\"color:#F07A3F\">Sin papeleo.</span>'"),
 (">One website. One app.</div>", ">Una web. Una app.</div>"), (">Everything connected.</div>", ">Todo conectado.</div>"),
 ("color:#fff\">Your restaurant.</span>", "color:#fff\">Tu restaurante.</span>"), ("color:#F07A3F\">One app.</span>", "color:#F07A3F\">Una app.</span>"),
]
for a, b in R: sub(a, b)
s = s.replace('<html>', '<html lang="es">', 1)
open(os.path.join(here, 'explainer_es.html'), 'w', encoding='utf-8').write(s)
# report English words that may have slipped through (visible strings only, rough check)
left = [w for w in ['Book', 'Guests', 'Table', 'Revenue', 'Shifts', 'Inbox', 'Your ', 'Ready', 'Send', 'Sent', 'Kitchen', 'Payslips', 'Invoice', 'Live', 'One app', 'Connected', 'Sick', 'November'] if re.search(r'[>\'"]\s*' + w, s)]
print('wrote explainer_es.html', '| check:', left or 'ok')

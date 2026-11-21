// The hexagon map (components/map). Each entry is [Uzbek, Russian, English].
const map: Record<string, [string, string, string]> = {
  'map.label': [
    'Joyingiz atrofidagi xarita',
    'Карта вокруг вашего места',
    'Map around your spot',
  ],
  'map.suggest.pin': ['Taklif qilingan joy {n}', 'Предложенное место {n}', 'Suggested spot {n}'],
  'map.suggest.pinIn': ['Taklif qilingan joy {n}, {place}', 'Предложенное место {n}, {place}', 'Suggested spot {n}, {place}'],
  'map.legend.suggested': ['Centrix taklif qilgan joylar', 'Места, которые предлагает Centrix', 'Spots Centrix suggests'],
  'map.legend.title': ['Xaritada', 'На карте', 'On the map'],
  'map.legend.spot': ['Sizning joyingiz', 'Ваше место', 'Your spot'],
  'map.legend.radius': ['{n} m doira', 'Круг {n} м', '{n} m circle'],
  'map.legend.competitors': ['Raqobatchilar', 'Конкуренты', 'Competitors'],
  'map.legend.complements': [
    'Mijoz olib keladigan do‘konlar',
    'Магазины, что приводят клиентов',
    'Shops that bring customers',
  ],
  'map.legend.anchors': [
    'Odam oqimi manbalari',
    'Что приводит людей',
    'What brings people',
  ],
  'map.legend.people': [
    'Shu yerda yashovchilar (taxmin)',
    'Жители (оценка)',
    'People living here (estimate)',
  ],
  'map.legend.fewer': ['kam', 'меньше', 'fewer'],
  'map.legend.more': ['ko‘p', 'больше', 'more'],
  'map.legend.walk': ['Piyoda {list} daqiqa', 'Пешком {list} мин', 'Walk {list} min'],
  'map.ring.min': ['{n} daq', '{n} мин', '{n} min'],
  'map.popup.metres': ['{n} m narida', 'в {n} м', '{n} m away'],
  'map.popup.people': ['≈ {n} kishi yashaydi', '≈ {n} жителей', '≈ {n} residents'],
  'map.unnamed': ['Nomi yozilmagan', 'Без названия', 'No name on the map'],
  'map.chain': ['tarmoq', 'сеть', 'chain'],
  'map.zoomIn': ['Yaqinlashtirish', 'Приблизить', 'Zoom in'],
  'map.zoomOut': ['Uzoqlashtirish', 'Отдалить', 'Zoom out'],
  'map.gestureDesktop': [
    'Xaritani kattalashtirish uchun Ctrl ni bosib turib aylantiring',
    'Чтобы изменить масштаб, крутите колесо с зажатым Ctrl',
    'Hold Ctrl and scroll to zoom the map',
  ],
  'map.gestureMac': [
    'Xaritani kattalashtirish uchun ⌘ ni bosib turib aylantiring',
    'Чтобы изменить масштаб, крутите колесо с зажатым ⌘',
    'Hold ⌘ and scroll to zoom the map',
  ],
  'map.gesturePhone': [
    'Xaritani ikki barmoq bilan suring',
    'Двигайте карту двумя пальцами',
    'Use two fingers to move the map',
  ],
  'map.pick': [
    'Joyni o‘zgartirish uchun xaritani bosing yoki belgini suring',
    'Нажмите на карту или перетащите метку, чтобы сменить место',
    'Click the map or drag the pin to move your spot',
  ],
  'map.failed': [
    'Xaritani ochib bo‘lmadi, lekin barcha raqamlar quyida bor.',
    'Карту не удалось открыть, но все цифры есть ниже.',
    'The map couldn’t open, but every figure is listed below.',
  ],
}

export default map

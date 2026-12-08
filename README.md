# Агент мультфильмов по хадисам «Сахих аль-Бухари»

Автономный конвейер: хадис → сценарий → проверки (шариат, реализм) → одобрение в Telegram →
анимация 2D (скелетные безликие персонажи, свет, камера, ткань) → озвучка → сборка → YouTube.

- `agent/rules/` — правила: реализм, качество, разрешённые источники картинок
- `agent/engine/` — движок анимации (rig, motion, lighting, camera, qa, generators)
- `agent/assets/` — поиск картинок на разрешённых сайтах, учёт лицензий, адаптация
- `scenes/` — сцены и фоны
- `.github/workflows/` — запуск на бесплатных серверах GitHub

Секреты (Settings → Secrets → Actions): `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`,
`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `PIXABAY_KEY`.

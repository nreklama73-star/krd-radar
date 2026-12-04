<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Dekor-KRD — ЧПУ раскрой 2000×4000 и 3D декор в Краснодаре</title>
<link rel="icon" type="image/png" href="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAACXBIWXMAAAsTAAALEwEAmpwYAAAAbUlEQVRYhe2WQQ6AIAwE5/+P9uYhiV6o0aS7yW7KQk0wZ2ZmZmaW7wB0gA5wA87A0wB8gA5wA87A0wB8gA5wA87A0wB8gA5wA87A0wB8gA5wA87A0wB8gA5wA87A0wB8gA5wA87A0/wE4c6x095R97AAAAABJRU5ErkJggg==">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Arial, sans-serif; }
  html { scroll-behavior: smooth; }
  body { background: #141619; color: #f3f4f6; line-height: 1.6; }
  .container { max-width: 1100px; margin: 0 auto; padding: 0 20px; }
  
  header { background: #181b20; border-bottom: 1px solid #2d323b; padding: 15px 0; position: sticky; top: 0; z-index: 100; }
  .header-inner { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 15px; }
  .logo { font-size: 24px; font-weight: 800; color: #fff; text-decoration: none; display: flex; align-items: center; gap: 10px; }
  .logo-badge { background: #e67e22; color: #fff; padding: 2px 8px; border-radius: 5px; font-size: 18px; }
  .logo span.accent { color: #e67e22; }
  .header-contacts { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
  .phone-link { color: #fff; text-decoration: none; font-weight: 700; font-size: 16px; }
  .phone-sub { display: block; font-size: 11px; color: #9ca3af; }
  
  .btn { display: inline-block; background: #e67e22; color: #fff; padding: 12px 20px; border-radius: 6px; text-decoration: none; font-weight: 600; border: none; cursor: pointer; text-align: center; font-size: 15px; transition: opacity 0.2s; }
  .btn:hover { opacity: 0.9; }
  .btn-max { background: #4b6bfb; }
  .btn-wa { background: #25D366; }
  .btn-tg { background: #2AABEE; }
  .btn-sm { padding: 8px 14px; font-size: 13px; }
  .btn-outline { background: transparent; border: 1px solid #e67e22; color: #e67e22; }

  .hero { padding: 65px 0; border-bottom: 1px solid #2d323b; background: #181b20; }
  .badge { display: inline-block; background: rgba(230, 126, 34, 0.15); color: #e67e22; padding: 6px 14px; border-radius: 20px; font-size: 14px; font-weight: 600; margin-bottom: 20px; }
  .hero h1 { font-size: 38px; line-height: 1.2; margin-bottom: 20px; max-width: 800px; }
  .hero p { font-size: 18px; color: #9ca3af; max-width: 700px; margin-bottom: 25px; }
  
  .info-box { background: #1e2126; border: 1px solid #2d323b; padding: 18px 22px; border-radius: 8px; margin-bottom: 25px; max-width: 720px; }
  .tags { display: flex; gap: 8px; margin-top: 12px; flex-wrap: wrap; }
  .tag { padding: 4px 10px; border-radius: 4px; font-size: 12px; font-weight: 700; color: #fff; }
  .actions { display: flex; gap: 12px; flex-wrap: wrap; }

  section { padding: 60px 0; border-bottom: 1px solid #2d323b; }
  h2 { font-size: 30px; margin-bottom: 10px; }
  .subtitle { color: #9ca3af; margin-bottom: 35px; font-size: 16px; }
  
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; }
  .card { background: #1e2126; border: 1px solid #2d323b; border-radius: 10px; padding: 25px; }
  .card-tag { color: #e67e22; font-size: 12px; font-weight: 700; text-transform: uppercase; display: block; margin-bottom: 8px; }
  .card h3 { font-size: 20px; margin-bottom: 10px; }
  .card p { color: #9ca3af; font-size: 15px; }

  .photo-card { background: #1e2126; border: 1px solid #2d323b; border-radius: 10px; overflow: hidden; display: flex; flex-direction: column; }
  .photo-wrap { width: 100%; height: 230px; background: #111316; overflow: hidden; }
  .photo-wrap img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .photo-caption { padding: 16px 20px; flex-grow: 1; }
  .photo-caption h4 { font-size: 16px; margin-bottom: 5px; color: #fff; }
  .photo-caption p { font-size: 13px; color: #9ca3af; }

  .specs { background: #1e2126; border-left: 4px solid #e67e22; padding: 20px 25px; border-radius: 0 8px 8px 0; margin-bottom: 25px; }
  .specs ul { list-style: none; display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 12px; margin-top: 12px; }
  .specs li::before { content: "▪ "; color: #e67e22; font-weight: bold; }

  .form-box { background: #1e2126; border: 1px solid #2d323b; border-radius: 12px; padding: 35px; max-width: 620px; margin: 0 auto; }
  .form-group { margin-bottom: 18px; }
  .form-group label { display: block; margin-bottom: 6px; font-size: 14px; color: #9ca3af; }
  .form-group input, .form-group textarea { width: 100%; padding: 12px; background: #141619; border: 1px solid #2d323b; border-radius: 6px; color: #fff; font-size: 15px; }
  .form-btns { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px; }

  #toast { visibility: hidden; min-width: 280px; background-color: #2ecc71; color: #fff; text-align: center; border-radius: 8px; padding: 14px 20px; position: fixed; z-index: 999; left: 50%; bottom: 30px; transform: translateX(-50%); font-weight: 600; box-shadow: 0 4px 15px rgba(0,0,0,0.4); }
  #toast.show { visibility: visible; }

  footer { padding: 40px 0; text-align: center; color: #9ca3af; font-size: 14px; }
  .footer-phones { margin: 15px 0; font-size: 18px; }
  .footer-phones a { color: #fff; text-decoration: none; margin: 0 10px; font-weight: 700; }

  @media (max-width: 768px) {
    .hero h1 { font-size: 28px; }
    .form-btns { grid-template-columns: 1fr; }
  }
</style>
</head>
<body>

<div id="toast">Номер +7 (927) 117-92-01 скопирован! Вставьте его в MAX</div>

<header>
  <div class="container header-inner">
    <a href="#" class="logo"><span class="logo-badge">DK</span> DEKOR<span class="accent">-KRD</span></a>
    <div class="header-contacts">
      <div>
        <a href="tel:+79271179201" class="phone-link">+7 (927) 117-92-01</a>
        <span class="phone-sub">MAX / WhatsApp / Telegram</span>
      </div>
      <div>
        <a href="tel:+79372257478" class="phone-link">+7 (937) 225-74-78</a>
        <span class="phone-sub">Звонки по цеху</span>
      </div>
      <a href="#portfolio" class="btn btn-outline btn-sm">Наши работы</a>
      <a href="#order" class="btn btn-sm">Расчет заказа</a>
    </div>
  </div>
</header>

<section class="hero">
  <div class="container">
    <span class="badge">Собственное производство в Краснодарском крае</span>
    <h1>Производство 3D-декора и крупноформатный ЧПУ-раскрой 2000×4000 мм</h1>
    <p>Изготавливаем объемные фасадные кассеты из композита, интерьерные 3D-панели, входные группы и нестандартные изделия из дерева, фанеры, пластиков и искусственного камня.</p>
    
    <div class="info-box">
      <div>Присылайте чертежи и эскизы на расчет по номеру: <strong>+7 (927) 117-92-01</strong></div>
      <div class="tags">
        <span class="tag" style="background: #4b6bfb;">MAX (работает без VPN)</span>
        <span class="tag" style="background: #25D366;">WhatsApp</span>
        <span class="tag" style="background: #2AABEE;">Telegram</span>
      </div>
    </div>

    <div class="actions">
      <button type="button" onclick="copyMax()" class="btn btn-max">Скопировать номер для MAX</button>
      <a href="tg://resolve?phone=79271179201" class="btn btn-tg">Открыть Telegram</a>
      <a href="https://wa.me" target="_blank" class="btn btn-wa">Открыть WhatsApp</a>
      <a href="#order" class="btn">Заявка на расчет</a>
    </div>
  </div>
</section>

<section id="services">
  <div class="container">
    <h2>Основные направления работы</h2>
    <p class="subtitle">Выполняем полный цикл (проектирование, раскрой, сборка, монтаж) и точный раскрой по вашим макетам.</p>
    <div class="grid">
      <div class="card">
        <span class="card-tag">Экстерьер и фасады</span>
        <h3>3D-фасады и кассеты из АКП</h3>
        <p>Фрезеровка, гибка и сборка полигональных объемных кассет из алюминиевых композитных панелей с оптимальной раскладкой листа без лишних отходов.</p>
      </div>
      <div class="card">
        <span class="card-tag">Интерьер и мебель</span>
        <h3>Авторский декор и 3D-панели</h3>
        <p>Изготовление рельефных стеновых панелей, перегородок, нестандартной мебели и эксклюзивных элементов интерьера из массива дерева, фанеры и акрилового камня.</p>
      </div>
      <div class="card">
        <span class="card-tag">Услуги производства</span>
        <h3>Крупноформатный ЧПУ-раскрой</h3>
        <p>Точная резка, выборка пазов и 3D-фрезеровка на станке с полем 2000×4000 мм. Работаем с композитом, фанерой, массивом, пластиками и искусственным камнем.</p>
      </div>
    </div>
  </div>
</section>

<section id="portfolio">
  <div class="container">
    <h2>Наше оборудование и работы</h2>
    <p class="subtitle">Реальные фото из нашего производственного цеха и готовые объекты.</p>
    <div class="grid">
      <div class="photo-card">
        <div class="photo-wrap"><img src="images/1" onerror="this.onerror=null;this.src='images/1.jpg';" alt="Работа 1"></div>
        <div class="photo-caption">
          <h4>3D-ворота и ограждение с подсветкой</h4>
          <p>Полигональные объемные панели из алюминиевого композита со встроенной LED-подсветкой</p>
        </div>
      </div>

      <div class="photo-card">
        <div class="photo-wrap"><img src="images/2" onerror="this.onerror=null;this.src='images/2.jpg';" alt="Работа 2"></div>
        <div class="photo-caption">
          <h4>Входная группа с 3D-кассетами</h4>
          <p>Проектирование, фрезеровка и монтаж объемного фасада из АКП</p>
        </div>
      </div>

      <div class="photo-card">
        <div class="photo-wrap"><img src="images/3" onerror="this.onerror=null;this.src='images/3.jpg';" alt="Работа 3"></div>
        <div class="photo-caption">
          <h4>Облицовка фасада и фриза</h4>
          <p>Комплексное оформление коммерческого здания композитными панелями</p>

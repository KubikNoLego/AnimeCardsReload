import { useEffect, useState } from "react";
import {
  ArrowRight,
  Backpack,
  CircleHelp,
  Coins,
  Gem,
  House,
  Image,
  PackageOpen,
  ShoppingBag,
  Sparkles,
  Trophy,
  UserRound,
} from "lucide-react";

const navigation = [
  { id: "home", label: "Главная", Icon: House },
  { id: "collection", label: "Коллекция", Icon: Backpack },
  { id: "banners", label: "Баннеры", Icon: Image },
  { id: "shop", label: "Магазин", Icon: ShoppingBag },
  { id: "top", label: "Топ", Icon: Trophy },
  { id: "profile", label: "Профиль", Icon: UserRound },
];

const pageDetails = {
  banners: {
    title: "Баннеры",
    description: "Здесь появятся события и баннеры с персонажами.",
    Icon: Image,
  },
  shop: {
    title: "Магазин",
    description: "Магазин и доступные предметы пока не подключены.",
    Icon: ShoppingBag,
  },
  top: {
    title: "Топ игроков",
    description: "Рейтинг появится, когда подключатся игровые данные.",
    Icon: Trophy,
  },
  profile: {
    title: "Профиль",
    description: "Профиль и личная статистика пока не подключены.",
    Icon: UserRound,
  },
};

function HomePage({ onNavigate, userName }) {
  return (
    <main className="home-page">
      <header className="home-header">
        <a
          aria-label="Anime Cards — главная"
          className="brand"
          href="#home"
          onClick={(event) => {
            event.preventDefault();
            onNavigate("home");
          }}
        >
          <span className="brand__mark">
            <Sparkles aria-hidden="true" size={20} />
          </span>
          <span className="brand__name">
            ANIME<span>CARDS</span>
          </span>
        </a>
        <button
          className="profile-shortcut"
          type="button"
          aria-label="Открыть профиль"
          onClick={() => onNavigate("profile")}
        >
          <UserRound aria-hidden="true" size={19} />
        </button>
      </header>

      <section className="welcome-panel">
        <div className="welcome-panel__copy">
          <span className="eyebrow">
            <Sparkles aria-hidden="true" size={14} />
            ТВОЯ АНИМЕ-ВСЕЛЕННАЯ
          </span>
          <h1>
            Привет,
            <br />
            {userName}!
          </h1>
          <p>Новые истории начинаются с одной карты.</p>
          <button
            className="primary-button"
            type="button"
            onClick={() => onNavigate("collection")}
          >
            Моя коллекция <ArrowRight aria-hidden="true" size={17} />
          </button>
        </div>
        <div aria-hidden="true" className="welcome-art">
          <div className="welcome-art__glow" />
          <div className="art-card art-card--back">
            <Sparkles size={22} />
          </div>
          <div className="art-card art-card--front">
            <Gem size={36} />
            <span>
              YOUR NEXT
              <br />
              FAVORITE
            </span>
          </div>
          <span className="art-spark art-spark--one">✦</span>
          <span className="art-spark art-spark--two">✧</span>
        </div>
      </section>

      <section aria-labelledby="stats-title" className="dashboard-section">
        <div className="section-heading">
          <div>
            <span className="eyebrow">ТВОИ ДОСТИЖЕНИЯ</span>
            <h2 id="stats-title">Мой прогресс</h2>
          </div>
          <button
            aria-label="Открыть профиль и статистику"
            className="icon-link"
            type="button"
            onClick={() => onNavigate("profile")}
          >
            <ArrowRight aria-hidden="true" size={18} />
          </button>
        </div>
        <div className="stats-grid">
          <article className="stat-card">
            <span className="stat-card__icon stat-card__icon--gold">
              <Coins aria-hidden="true" size={18} />
            </span>
            <span className="stat-card__label">Баланс</span>
            <strong>—</strong>
            <span className="stat-card__note">нет данных</span>
          </article>
          <article className="stat-card">
            <span className="stat-card__icon stat-card__icon--pink">
              <Gem aria-hidden="true" size={18} />
            </span>
            <span className="stat-card__label">Карты</span>
            <strong>—</strong>
            <span className="stat-card__note">нет данных</span>
          </article>
          <article className="stat-card">
            <span className="stat-card__icon stat-card__icon--blue">
              <Sparkles aria-hidden="true" size={18} />
            </span>
            <span className="stat-card__label">Предметы</span>
            <strong>—</strong>
            <span className="stat-card__note">нет данных</span>
          </article>
        </div>
      </section>

      <section aria-labelledby="banner-title" className="event-panel">
        <div className="event-panel__decoration" aria-hidden="true">
          <Sparkles size={26} />
        </div>
        <div className="event-panel__copy">
          <span className="eyebrow">СОБЫТИЯ</span>
          <h2 id="banner-title">Время новых открытий</h2>
          <p>Информация о текущих баннерах скоро появится здесь.</p>
          <button
            className="text-button"
            type="button"
            onClick={() => onNavigate("banners")}
          >
            К баннерам <ArrowRight aria-hidden="true" size={16} />
          </button>
        </div>
      </section>

      <section aria-labelledby="shortcuts-title" className="shortcuts-section">
        <div className="section-heading">
          <div>
            <span className="eyebrow">БЫСТРЫЙ ДОСТУП</span>
            <h2 id="shortcuts-title">Разделы игры</h2>
          </div>
        </div>
        <div className="shortcut-grid">
          <button
            className="shortcut-card"
            type="button"
            onClick={() => onNavigate("collection")}
          >
            <span className="shortcut-card__icon shortcut-card__icon--violet">
              <Backpack aria-hidden="true" size={20} />
            </span>
            <span>
              <strong>Коллекция</strong>
              <small>Карты и предметы</small>
            </span>
            <ArrowRight
              aria-hidden="true"
              className="shortcut-card__arrow"
              size={17}
            />
          </button>
          <button
            className="shortcut-card"
            type="button"
            onClick={() => onNavigate("shop")}
          >
            <span className="shortcut-card__icon shortcut-card__icon--green">
              <ShoppingBag aria-hidden="true" size={20} />
            </span>
            <span>
              <strong>Магазин</strong>
              <small>Предметы и наборы</small>
            </span>
            <ArrowRight
              aria-hidden="true"
              className="shortcut-card__arrow"
              size={17}
            />
          </button>
        </div>
      </section>

      <footer className="home-footer">
        <CircleHelp aria-hidden="true" size={15} />
        Игровые данные появятся после подключения профиля
      </footer>
    </main>
  );
}

function CollectionPage() {
  const [activeCollection, setActiveCollection] = useState("cards");
  const isCards = activeCollection === "cards";

  return (
    <main className="content-page">
      <span className="eyebrow">МОЁ СОБРАНИЕ</span>
      <h1>Коллекция</h1>
      <div aria-label="Раздел коллекции" className="collection-switch">
        <button
          aria-pressed={isCards}
          className={`collection-switch__item${isCards ? " collection-switch__item--active" : ""}`}
          onClick={() => setActiveCollection("cards")}
          type="button"
        >
          <Gem aria-hidden="true" size={16} />
          Карты
        </button>
        <button
          aria-pressed={!isCards}
          className={`collection-switch__item${!isCards ? " collection-switch__item--active" : ""}`}
          onClick={() => setActiveCollection("items")}
          type="button"
        >
          <PackageOpen aria-hidden="true" size={16} />
          Предметы
        </button>
      </div>
      <section className="empty-state">
        <span className="empty-state__icon">
          {isCards ? (
            <Gem aria-hidden="true" size={30} />
          ) : (
            <PackageOpen aria-hidden="true" size={30} />
          )}
        </span>
        <h2>{isCards ? "Карты пока не найдены" : "Предметов пока нет"}</h2>
        <p>
          {isCards
            ? "Личные карты появятся здесь, когда подключится игровой профиль."
            : "Личные предметы появятся здесь, когда подключится игровой профиль."}
        </p>
      </section>
    </main>
  );
}

function ComingSoonPage({ page }) {
  const { title, description, Icon } = page;

  return (
    <main className="content-page">
      <span className="eyebrow">ANIME CARDS</span>
      <h1>{title}</h1>
      <section className="empty-state">
        <span className="empty-state__icon">
          <Icon aria-hidden="true" size={30} />
        </span>
        <h2>Скоро здесь</h2>
        <p>{description}</p>
      </section>
    </main>
  );
}

function App() {
  const [activePage, setActivePage] = useState("home");
  const telegram = window.Telegram?.WebApp;
  const [userName] = useState(
    () => telegram?.initDataUnsafe?.user?.first_name?.trim() || "коллекционер",
  );

  useEffect(() => {
    if (!telegram) return undefined;

    telegram.ready();
    telegram.expand();
    telegram.setHeaderColor?.("#0d0d16");
    telegram.setBackgroundColor?.("#0d0d16");

    const root = document.documentElement;
    const updateViewport = () => {
      root.style.setProperty(
        "--app-viewport-height",
        `${telegram.viewportHeight || window.innerHeight}px`,
      );
      root.style.setProperty(
        "--app-safe-area-top",
        `${telegram.safeAreaInset?.top ?? 0}px`,
      );
      root.style.setProperty(
        "--app-safe-area-bottom",
        `${telegram.safeAreaInset?.bottom ?? 0}px`,
      );
      root.style.setProperty(
        "--app-content-safe-top",
        `${telegram.contentSafeAreaInset?.top ?? 0}px`,
      );
      root.style.setProperty(
        "--app-content-safe-bottom",
        `${telegram.contentSafeAreaInset?.bottom ?? 0}px`,
      );
    };

    updateViewport();
    telegram.onEvent("viewportChanged", updateViewport);
    telegram.onEvent("safeAreaChanged", updateViewport);
    telegram.onEvent("contentSafeAreaChanged", updateViewport);

    return () => {
      telegram.offEvent("viewportChanged", updateViewport);
      telegram.offEvent("safeAreaChanged", updateViewport);
      telegram.offEvent("contentSafeAreaChanged", updateViewport);
      root.style.removeProperty("--app-viewport-height");
      root.style.removeProperty("--app-safe-area-top");
      root.style.removeProperty("--app-safe-area-bottom");
      root.style.removeProperty("--app-content-safe-top");
      root.style.removeProperty("--app-content-safe-bottom");
    };
  }, [telegram]);

  useEffect(() => {
    if (!telegram?.BackButton) return undefined;

    const handleBack = () => setActivePage("home");
    if (activePage === "home") {
      telegram.BackButton.hide();
    } else {
      telegram.BackButton.show();
      telegram.onEvent("backButtonClicked", handleBack);
    }

    return () => {
      telegram.offEvent("backButtonClicked", handleBack);
      telegram.BackButton.hide();
    };
  }, [activePage, telegram]);

  const navigate = (page) => {
    if (page === activePage) return;
    telegram?.HapticFeedback?.impactOccurred?.("soft");
    setActivePage(page);
  };

  return (
    <div className="app-shell">
      {activePage === "home" && (
        <HomePage onNavigate={navigate} userName={userName} />
      )}
      {activePage === "collection" && <CollectionPage />}
      {pageDetails[activePage] && (
        <ComingSoonPage page={pageDetails[activePage]} />
      )}
      <nav aria-label="Основная навигация" className="bottom-menu">
        {navigation.map(({ id, label, Icon }) => (
          <button
            aria-current={activePage === id ? "page" : undefined}
            className={`bottom-menu__item${activePage === id ? " bottom-menu__item--active" : ""}`}
            key={id}
            onClick={() => navigate(id)}
            type="button"
          >
            <Icon aria-hidden="true" size={20} strokeWidth={1.8} />
            <span>{label}</span>
          </button>
        ))}
      </nav>
    </div>
  );
}

export default App;

import { useCallback, useEffect, useRef, useState } from "react";
import Card from "./components/Card";
import Field from "./components/Field";
import Select from "./components/Select";
import Preview from "./components/Preview";
import { Search } from "lucide-react";
import axios from "axios";

const API_URL = (
  import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000"
).replace(/\/$/, "");
const PAGE_SIZE = 30;

const SearchPage = () => {
  const [rarities, setRarities] = useState([]);
  const [verses, setVerses] = useState([]);
  const [cards, setCards] = useState([]);
  const [loading, setLoading] = useState(false);

  const [selectedVerse, setVerse] = useState(-1);
  const [selectedRarity, setRarity] = useState(-1);
  const [selectedCard, setCard] = useState(null);
  const [search, setSearch] = useState("");

  const loadingRef = useRef(false);
  const hasMoreRef = useRef(true);
  const offsetRef = useRef(0);
  const filtersRef = useRef({ search: "", verse: -1, rarity: -1 });

  const mapCard = (card) => ({
    id: card.id,
    name: card.name,
    verse: card.verse.name,
    shiny: card.shiny,
    link: card.icon,
    rarity: card.rarity.name,
    value: card.value,
  });

  const buildUrl = useCallback((offset) => {
    const params = new URLSearchParams({ offset: offset, limit: PAGE_SIZE });
    const { search: q, verse, rarity } = filtersRef.current;
    if (q?.trim()) params.set("name", q.trim());
    if (Number(verse) > 0) params.set("verse_id", verse);
    if (Number(rarity) > 0) params.set("rarity_id", rarity);
    return `${API_URL}/v1/cards?${params.toString()}`;
  }, []);

  const fetchCards = useCallback(
    (offset = 0, append = false) => {
      if (loadingRef.current) return;
      if (append && !hasMoreRef.current) return;
      loadingRef.current = true;
      setLoading(true);
      axios
        .get(buildUrl(offset))
        .then((response) => {
          const currentCards = response.data.map(mapCard);
          if (currentCards.length < PAGE_SIZE) {
            hasMoreRef.current = false;
          }
          if (append) {
            setCards((prev) => {
              const seen = new Set(prev.map((c) => c.id));
              const fresh = currentCards.filter((c) => !seen.has(c.id));
              offsetRef.current = prev.length + fresh.length;
              return [...prev, ...fresh];
            });
          } else {
            offsetRef.current = currentCards.length;
            setCards(currentCards);
          }
          loadingRef.current = false;
          setLoading(false);
        })
        .catch(() => {
          loadingRef.current = false;
          setLoading(false);
        });
    },
    [buildUrl],
  );

  const resetAndFetch = useCallback(() => {
    offsetRef.current = 0;
    hasMoreRef.current = true;
    fetchCards(0, false);
  }, [fetchCards]);

  const fetchRarities = () => {
    axios.get(`${API_URL}/v1/rarities`).then((response) => {
      const currentRarities = response.data;
      setRarities([
        {
          id: -1,
          name: "Все",
        },
        ...currentRarities,
      ]);
    });
  };

  const fetchVerses = () => {
    axios.get(`${API_URL}/v1/verses`).then((response) => {
      const currentVerses = response.data;
      setVerses([
        {
          id: -1,
          name: "Все",
        },
        ...currentVerses,
      ]);
    });
  };

  useEffect(() => {
    fetchRarities();
    fetchVerses();
  }, []);

  useEffect(() => {
    const onScroll = () => {
      if (loadingRef.current || !hasMoreRef.current) return;
      const nearBottom =
        window.innerHeight + window.scrollY >= document.body.scrollHeight - 500;
      if (nearBottom) {
        fetchCards(offsetRef.current, true);
      }
    };
    window.addEventListener("scroll", onScroll);
    return () => window.removeEventListener("scroll", onScroll);
  }, [fetchCards]);

  useEffect(() => {
    filtersRef.current = {
      search,
      verse: Number(selectedVerse),
      rarity: Number(selectedRarity),
    };
    const t = setTimeout(resetAndFetch, 400);
    return () => clearTimeout(t);
  }, [search, selectedVerse, selectedRarity, resetAndFetch]);

  return (
    <>
      <section className="navigation">
        <Field
          Icon={Search}
          placeholder={"Поиск персонажа"}
          value={search}
          onChange={setSearch}
        />
        <Select name={"Редкость"} options={rarities} onChange={setRarity} />
        <Select name={"Вселенная"} options={verses} onChange={setVerse} />
      </section>
      <section className="cards_grid" id="cards">
        {cards.map((card) => (
          <Card key={card.id} card={card} onClick={setCard} />
        ))}
      </section>
      {loading && <p className="cards-loading">Загрузка…</p>}
      {selectedCard && (
        <Preview card={selectedCard} onClose={() => setCard(null)} />
      )}
    </>
  );
};

export default SearchPage;

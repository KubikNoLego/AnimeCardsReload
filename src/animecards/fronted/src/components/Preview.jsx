
const Preview = ({ card, onClose }) => {
    if (!card) return null;

    return (
        <section className="preview">
            <button className="preview__close" onClick={onClose} aria-label="Закрыть превью">×</button>
            <div className="preview__card">
                <div className="preview__image">
                    <img src={card.link} alt={card.name} />
                </div>
                <div className="preview__info">
                    <h2 className="preview__name">{card.name}</h2>
                    <p className="preview__verse">{card.verse}</p>
                    {(card.rarity || card.value != null) && (
                        <div className="preview__stats">
                            {card.rarity && <span className="preview__rarity">{card.rarity}</span>}
                            {card.value != null && <span className="preview__value">{card.value} ¥</span>}
                        </div>
                    )}
                </div>
            </div>
        </section>
    )
}

export default Preview;

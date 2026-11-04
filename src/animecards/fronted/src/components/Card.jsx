const Card = ({ card, onClick }) => {
    return (
        <button
            className={`card ${card.shiny ? "shiny" : ''}`}
            onClick={() => onClick(card)}>
            <div className="card__preview">
                <img
                    src={card.link}
                    alt={card.name}
                />
            </div>
            <div className="card__info">
                <span className="card__name">{card.name}</span>
                <span className="card__verse">{card.verse}</span>
            </div>
        </button >
    )
}

export default Card;

const Select = ({ name, className, options, onChange }) => {
    return (
        <div className={`filter-group${className ? ` ${className}` : ''}`}>
            < div className="select_name" >
                {name}
            </div >
            <select name={name} id={`${name}-select`} className="select" onChange={(e) => onChange?.(e.target.value)} >
                {options.map(option => <option value={option.id} key={`${name}-${option.id}`}>{option.name}</option>)
                }
            </select >
        </div>
    )
}

export default Select;

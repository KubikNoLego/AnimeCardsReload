const Field = ({ className, placeholder, defaultvalue, value, onChange, Icon = null, label = null }) => {
    const inputProps = { placeholder }
    if (value !== undefined) {
        inputProps.value = value
        inputProps.onChange = (e) => onChange?.(e.target.value)
    } else {
        inputProps.defaultValue = defaultvalue
    }
    return (
        <div className={`filter-group${className ? ` ${className}` : ''}`}>
            <div className="select_name" aria-hidden={!label}>{label ?? ""}</div>
            <label className="search-field">
                {Icon ? <Icon size={14} /> : ""}
                <input {...inputProps} autoComplete={false} />
            </label>
        </div>
    )
}

export default Field

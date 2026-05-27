def require_columns(df, cols, name='dataframe'):
    missing=[c for c in cols if c not in df.columns]
    if missing: raise ValueError(f'{name} missing required columns: {missing}')
    return True

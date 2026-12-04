FONTS={'plain':('Oddiy','12:34','0123456789'),'double':('Qalin','𝟏𝟐:𝟑𝟒','𝟘𝟙𝟚𝟛𝟜𝟝𝟞𝟟𝟠𝟡'),'circled':('Doirali','①②:③④','⓪①②③④⑤⑥⑦⑧⑨'),'sans':('Sans qalin','𝟭𝟮:𝟯𝟰','𝟬𝟭𝟮𝟯𝟰𝟱𝟲𝟳𝟴𝟵'),'super':('Yuqori indeks','¹²:³⁴','⁰¹²³⁴⁵⁶⁷⁸⁹')}
def format_digits(value,font):
    table=FONTS.get(font,FONTS['plain'])[2]
    return ''.join(table[int(c)] if c.isdigit() else c for c in value)

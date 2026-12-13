"""Case scope and brief retrieval helpers."""
from pathlib import Path
from data_loader import DATA
def campaign_brief(campaign_id:str, data_dir:Path=DATA)->str:
    for p in (data_dir/'campaign_briefs').glob('*.md'):
        text=p.read_text(encoding='utf-8')
        if f'`{campaign_id}`' in text:return text
    return ''

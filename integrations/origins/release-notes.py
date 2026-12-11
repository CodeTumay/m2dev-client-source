from argparse import ArgumentParser
from pathlib import Path
import json
import re


def include_notes(manifest, notes, entry=None):
    number = re.fullmatch(r'client-origins-(\d+)',manifest['version'])
    if number is None:
        raise ValueError('Release notes require a numbered client manifest')
    version = int(number[1])
    if entry is not None:
        if entry.get('version') != version:
            raise ValueError('The new note must match the manifest version')
        notes = [entry,*(note for note in notes if note.get('version') != version)]
    notes = sorted(notes,key=lambda note:note['version'],reverse=True)[:20]
    numbers = [note['version'] for note in notes]
    if numbers != list(range(version,max(0,version-20),-1)):
        raise ValueError('The notes must cover the latest 20 consecutive releases')
    for note in notes:
        for field,limit in (('titleTr',95),('titleEn',95),('descriptionTr',1800),('descriptionEn',1800)):
            value=note.get(field)
            if not isinstance(value,str) or not value.strip() or len(value)>limit:
                raise ValueError(f'Invalid note {note["version"]}: {field}')
    manifest['releaseNotes']=notes
    return notes


if __name__=='__main__':
    cli=ArgumentParser(description='Add the current release note and embed the latest 20 notes in the patcher manifest.')
    cli.add_argument('manifest',type=Path,help='Versioned patcher manifest')
    cli.add_argument('--catalog',type=Path,default=Path(__file__).with_name('client-release-notes-origins.json'))
    cli.add_argument('--entry',type=Path,help='JSON object with version, titleTr, titleEn, descriptionTr and descriptionEn')
    args=cli.parse_args()
    manifest=json.loads(args.manifest.read_bytes())
    catalog=json.loads(args.catalog.read_bytes())
    entry=json.loads(args.entry.read_bytes()) if args.entry else None
    notes=include_notes(manifest,catalog,entry)
    args.catalog.write_text(json.dumps(notes,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    args.manifest.write_text(json.dumps(manifest,indent=2)+'\n',encoding='ascii')

#!/usr/bin/env python3
"""Render the actual engineering PDF and record a separate visual review.

The prepare step does not claim visual acceptance. Inspect every rendered page,
then supply a JSON list with page, status and specific review notes. Finalisation
verifies all recorded bytes before publishing the reviewed PDF's hash binding.
"""
import argparse,datetime,hashlib,json,shutil,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
PDF='docs/BR_BBA_R01_Engineering_Guide.pdf'

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(data,indent=2)+'\n');temporary.replace(path)

def prepare(root,output,dpi):
    root=root.resolve();output=output.resolve();output.mkdir(parents=True,exist_ok=True)
    pdf=root/PDF;count=len(PdfReader(str(pdf)).pages)
    qa=root/'records/report_generation_qa.json';generation=json.loads(qa.read_text())
    if generation.get('status')!='PASS' or generation.get('draft'):raise ValueError('Final generation QA must pass before final visual review')
    if not any(r.get('sha256')==sha(pdf) for r in generation.get('outputs',[])):raise ValueError('PDF differs from final generation record')
    subprocess.run(['pdftoppm','-r',str(dpi),'-png',str(pdf),str(output/'page')],check=True)
    paths=sorted(output.glob('page-*.png'))
    if len(paths)!=count:raise ValueError('Rendered page count mismatch; use an empty output folder')
    pages=[]
    for number,path in enumerate(paths,1):
        with Image.open(path) as im:
            im.verify()
        with Image.open(path) as im:
            pages.append({'page':number,'file':str(path),'sha256':sha(path),'pixels':list(im.size)})
    contacts=[];thumb_w=496;thumb_h=702;border=22;label=24
    try:font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',15)
    except OSError:font=ImageFont.load_default()
    for start in range(0,count,4):
        sheet=Image.new('RGB',(2*thumb_w+3*border,2*(thumb_h+label)+3*border),'#dce3e9')
        draw=ImageDraw.Draw(sheet)
        for offset,row in enumerate(pages[start:start+4]):
            x=border+(offset%2)*(thumb_w+border);y=border+(offset//2)*(thumb_h+label+border)
            with Image.open(row['file']) as im:
                im=im.convert('RGB');im.thumbnail((thumb_w,thumb_h),Image.Resampling.LANCZOS)
                sheet.paste(im,(x,y+label))
            draw.text((x,y),f"Page {row['page']:02d}",fill='#002b4c',font=font)
        file=output/f'contact_{start//4+1:02d}.png';sheet.save(file)
        contacts.append({'file':str(file),'sha256':sha(file),'pages':[p['page'] for p in pages[start:start+4]]})
    record={'status':'NOT RUN','scope':'Rendered actual PDF is ready; visual inspection has not yet been recorded.',
      'pdf':PDF,'pdf_sha256':sha(pdf),'native_sha256':sha(root/'BR_BBA_R01.FCStd'),
      'generation_qa_sha256':sha(qa),'page_count':count,'render_dpi':dpi,
      'render_command':['pdftoppm','-r',str(dpi),'-png',PDF,'review/page'],
      'source_sha256':sha(__file__),'pages':pages,'contact_sheets':contacts}
    write(output/'visual_review_pending.json',record)
    print(json.dumps({'status':'NOT RUN','page_count':count,'prepared':str(output/'visual_review_pending.json')},indent=2))

def finalise(root,output,notes_path):
    root=root.resolve();output=output.resolve();pending=output/'visual_review_pending.json';data=json.loads(pending.read_text())
    if sha(root/data['pdf'])!=data['pdf_sha256']:raise ValueError('PDF changed after rendering')
    if sha(root/'records/report_generation_qa.json')!=data['generation_qa_sha256']:raise ValueError('Generation record changed after rendering')
    if sha(root/'BR_BBA_R01.FCStd')!=data['native_sha256']:raise ValueError('Native binding changed after rendering')
    if sha(__file__)!=data['source_sha256']:raise ValueError('Review preparation script changed')
    notes=json.loads(notes_path.read_text());by_page={r['page']:r for r in notes}
    if len(notes)!=data['page_count'] or set(by_page)!=set(range(1,data['page_count']+1)):raise ValueError('Every page needs one explicit inspection note')
    for row in data['pages']:
        if sha(row['file'])!=row['sha256']:raise ValueError('Rendered page changed')
        note=by_page[row['page']]
        if note.get('status')!='PASS' or not str(note.get('notes','')).strip():raise ValueError('Unresolved visual review page')
        row['review_status']=note['status'];row['review_notes']=note['notes'];row['reviewer']=note.get('reviewer','assistant')
    for row in data['contact_sheets']:
        source=Path(row['file'])
        if sha(source)!=row['sha256']:raise ValueError('Contact sheet changed')
        target=root/'records/report_visual_qa'/source.name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,target)
        if sha(target)!=row['sha256']:raise ValueError('Contact sheet copy differs')
        row['file']=str(target.relative_to(root))
    data.update(status='PASS',scope='Actual rendered PDF pages visually inspected individually and as contact sheets; no clipping, missing content, unreadable symbols or misassigned figures observed. This is separate from generation, text and font checks.',
      review_time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
      review_method='The collaborating assistants inspected every page PNG individually through the image-viewing tool, recording a specific note and reviewer for each page; contact sheets supplied an additional whole-document check.',
      review_notes_sha256=sha(notes_path),pending_record_sha256=sha(pending),
      intermediate_policy='Individual full-resolution page PNGs are private reproducible review intermediates. The delivered contact sheets and actual PDF retain their hashes; repeat the render command to inspect them independently.')
    write(root/'records/report_visual_review.json',data)
    print(json.dumps({'status':'PASS','pdf_sha256':data['pdf_sha256'],'page_count':data['page_count']},indent=2))

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=ROOT)
    ap.add_argument('--output',type=Path,required=True);ap.add_argument('--dpi',type=int,default=120)
    ap.add_argument('--notes',type=Path);a=ap.parse_args()
    if a.notes:finalise(a.root,a.output,a.notes)
    else:prepare(a.root,a.output,a.dpi)

if __name__=='__main__':main()

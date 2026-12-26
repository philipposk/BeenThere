"""Full App browser regression, synthetic TopoJSON and in-memory linked maps.
Run: python test-compare.py http://127.0.0.1:46182/ (Playwright + Chromium).
"""
import base64, json, os, sys
from playwright.sync_api import sync_playwright
base = sys.argv[1]
# Countries are named for understandable test output; all geometry and marks synthetic.
ids = [('208','Denmark'), ('300','Greece'), ('250','France'), ('276','Germany'), ('380','Italy'), ('620','Portugal'), ('724','Spain')]
arcs = [[[i*10,10],[i*10,11],[i*10+1,11],[i*10+1,10],[i*10,10]] for i in range(len(ids))]
topo = {'type':'Topology','objects':{'countries':{'type':'GeometryCollection','geometries':[{'type':'Polygon','id':id,'properties':{'name':name},'arcs':[[i]]} for i,(id,name) in enumerate(ids)]}},'arcs':arcs}
mine={'208':{'cat':'visited','visits':[]},'300':'visited','250':'wishlist','276':'wishlist','380':{'cat':'c_fixture','visits':[]}}
partner={'208':'visited','250':{'cat':'visited','visits':[]},'276':'wishlist','300':'wishlist','620':'wishlist','724':{'cat':'c_fixture','visits':[]}}
def link(m):
    return base+'#s='+base64.urlsafe_b64encode(json.dumps({'v':1,'s':m,'c':[],'h':[]}).encode()).decode().rstrip('=')
errors=[]
checks=0
def check(label, actual, expected):
    global checks
    checks+=1
    if actual != expected:
        errors.append(label)
        print('FAIL',label,repr(actual),'expected',repr(expected))
    else: print('PASS',label)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
    for width in [1280,393]:
        ctx=browser.new_context(viewport={'width':width,'height':844},service_workers='block')
        def route(r):
            u=r.request.url
            if u.startswith(base): r.continue_()
            elif 'world-atlas@2/countries-110m.json' in u: r.fulfill(json=topo)
            else: r.abort()
        ctx.route('**/*',route)
        page=ctx.new_page()
        page.add_init_script('localStorage.setItem("beenthere.statuses",'+json.dumps(json.dumps(mine))+');localStorage.setItem("beenthere.categories",'+json.dumps(json.dumps([{'id':'c_fixture','label':'Future idea','color':'#A8567B','builtin':False}]))+');')
        page.goto(base,wait_until='domcontentloaded')
        page.get_by_role('button',name='Settings',exact=True).click(timeout=15000)
        page.get_by_role('button',name='Open compare →').click()
        box=page.get_by_placeholder('Paste their BeenThere share link…')
        compare=page.get_by_role('button',name='Compare',exact=True)
        box.fill(link(partner)); compare.click()
        for cls, expected in [('both',['Denmark']),('only-me',['Greece']),('only-them',['France'])]:
            check(f'{width}: {cls} list excludes wishes/custom',page.locator('.compare-section-'+cls+' .compare-name').all_text_contents(),expected)
        check(f'{width}: counters',page.locator('.compare-stat .n').all_text_contents(),['1','1','1'])
        box.fill('not a link'); compare.click()
        check(f'{width}: invalid input removes old result',page.locator('.compare-body').count(),0)
        check(f'{width}: invalid-input feedback',page.locator('.compare-error').text_content(),'Could not parse share link.')
        box.fill(link({'620':'wishlist'})); box.press('Enter')
        check(f'{width}: valid retry, no partner visits',page.locator('.compare-stat .n').all_text_contents(),['0','2','0'])
        check(f'{width}: valid retry clears error',page.locator('.compare-error').count(),0)
        check(f'{width}: local map unchanged',page.evaluate('JSON.parse(localStorage.getItem("beenthere.statuses"))'),mine)
        ctx.close()
    browser.close()
print(f'{checks-len(errors)}/{checks} checks passed')
sys.exit(bool(errors))

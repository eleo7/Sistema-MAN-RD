from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1000})
    page.goto('http://127.0.0.1:5000/cronograma-ptp')
    page.evaluate('''() => {
      const records=Array.from({length:20},(_,i)=>({id:'scroll-'+i,version:1,day:month+'-01',team:'RD '+i,substation:'GOL 25',ose:String(i),team_type:'Poda',service:'Inspeção',priority:'media',review:'pendente',notes:''}));
      localStorage.setItem(STORAGE_KEY,JSON.stringify(records));return load();
    }''')
    stack=page.locator('.day-card-list').first
    stack.scroll_into_view_if_needed()
    assert page.locator('#calendar-view').evaluate('(el)=>el.scrollHeight===el.clientHeight')
    box=stack.bounding_box();page.mouse.move(box['x']+30,box['y']+45)
    before=page.evaluate('scrollY')
    page.mouse.wheel(0,180)
    page.wait_for_function("document.querySelector('.day-card-list').scrollTop>100")
    assert abs(page.evaluate('scrollY')-before)<2
    page.evaluate('load()')
    assert stack.evaluate('(el)=>el.scrollTop')>100
    stack.evaluate('(el)=>{el.scrollTop=el.scrollHeight;}')
    page.mouse.wheel(0,250)
    page.wait_for_function('(before)=>scrollY>before+100',arg=before)
    # Move back over the same day, then verify upward chaining at its top.
    stack.scroll_into_view_if_needed()
    stack.evaluate('(el)=>{el.scrollTop=0;}')
    box=stack.bounding_box();page.mouse.move(box['x']+30,box['y']+45)
    before=page.evaluate('scrollY')
    page.mouse.wheel(0,-250)
    page.wait_for_function('(before)=>scrollY<before-100',arg=before)
    assert stack.evaluate('(el)=>el.scrollTop')==0
    browser.close()
print('Scroll passed: day scrolling, page continuation at bottom/top, no third scroll area, position preserved after refresh.')

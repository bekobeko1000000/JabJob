from xml.sax.saxutils import escape as e
skills = {
 'medical_front_desk': ('Medical front desk', 'clinic, patient, appointments, medical, hospital'),
 'front_desk': ('Front desk', 'reception, check-in, check in, welcome guests, greeting'),
 'booking_systems': ('Booking systems', 'opera, booking, reservations, pms, fidelio'),
 'phone_etiquette': ('Phone etiquette', 'phone calls, answering calls, switchboard'),
 'cash_handling': ('Cash handling', 'cash, till, cashier, pos, point of sale'),
 'customer_service': ('Customer service', 'customers, customer care, complaints, service'),
 'upselling': ('Upselling', 'upsell, cross-sell, recommend'),
 'coffee_making': ('Espresso and coffee', 'espresso, latte, coffee, cappuccino, barista'),
 'latte_art': ('Latte art', 'latte art'),
 'food_service': ('Table service', 'serving, tables, waiter, waitress, menu, orders'),
 'food_safety': ('Food safety', 'hygiene, haccp, food safety'),
 'retail_sales': ('Retail sales', 'retail, shop, store, sales floor'),
 'visual_merch': ('Visual merchandising', 'merchandising, display, window'),
 'inventory': ('Stock and inventory', 'stock, inventory, stocktake'),
 'call_handling': ('Inbound calls', 'inbound, call centre, call center, helpdesk'),
 'outbound_sales': ('Outbound calls and telesales', 'outbound, telesales, cold call'),
 'crm_tools': ('CRM tools', 'crm, salesforce, hubspot, odoo, zendesk'),
 'typing': ('Fast typing', 'typing, data entry'),
 'negotiation': ('Negotiation', 'negotiate, negotiation, closing'),
 'product_demo': ('Product demos', 'demo, sampling, product launch, demonstrate'),
 'public_speaking': ('Public speaking', 'presenting, presentation, speaking, microphone, mc, host'),
 'event_hosting': ('Event hosting', 'events, ushering, usher, hostess, host'),
 'brand_ambassador': ('Brand ambassador', 'ambassador, activation, brand'),
 'property_sales': ('Property sales', 'real estate, property, units, compound, off-plan'),
 'site_visits': ('Client site visits', 'site visit, viewing, showing'),
 'teaching': ('Teaching', 'teaching, teacher, lessons, tutor, students'),
 'ielts': ('IELTS and exam prep', 'ielts, toefl, exam'),
 'acting_drama': ('Drama acting', 'drama, acting, actor, actress, monologue, scene'),
 'acting_comedy': ('Comedy', 'comedy, comic, funny'),
 'voice_over': ('Voice-over', 'voice over, voice-over, dubbing'),
 'improv': ('Improvisation', 'improv, improvisation'),
 'runway': ('Runway', 'runway, catwalk, fashion show'),
 'photo_modelling': ('Photo modelling', 'photo shoot, photoshoot, modelling, modeling'),
 'guest_relations': ('Guest relations', 'guest relations, vip, concierge, guest experience'),
 'complaint_handling': ('Handling complaints', 'complaint, upset guest, angry customer'),
 'social_media': ('Social media', 'instagram, tiktok, social media, content'),
 'driving_licence': ('Driving licence', 'driving licence, driving license, car'),
}
# The 15 Cairo launch role templates, from section 4 of the product concept v0.3.
# The Vesume prompts are the concept's own wording; questions are suggestions the
# job chat offers and the employer can change.
roles = [
 ('receptionist','Front desk receptionist','receptionist, reception, front desk, front office, hotel receptionist, office receptionist', False,
  ['front_desk','booking_systems','phone_etiquette','customer_service','complaint_handling'],
  'In English, welcome a visitor and tell us about your front-desk experience.',
  ['A guest says their room is not ready and is upset. What do you say?','Which booking or front-desk systems have you used?','Describe a shift where you handled many visitors at once.']),
 ('guest_relations','Guest relations officer','guest relations, guest relation, guest experience, concierge', False,
  ['guest_relations','complaint_handling','customer_service','front_desk'],
  'Describe how you turned an unhappy guest into a happy one.',
  ['A VIP guest complains about noise at night. How do you handle it?','Tell us about a time you went beyond what a guest expected.','How do you remember returning guests and their preferences?']),
 ('medical_receptionist','Medical receptionist','medical receptionist, clinic receptionist, hospital receptionist, patient coordinator, clinic, patient', False,
  ['medical_front_desk','phone_etiquette','booking_systems','customer_service','complaint_handling'],
  'A patient calls to book and is worried. Show us how you would answer.',
  ['A patient has waited an hour past their appointment and is angry. What do you say?','How do you keep patient information private at a busy desk?','Which clinic or booking systems have you used?']),
 ('call_centre','Call centre agent, English','call centre, call center, customer support agent, contact centre, contact center, english call centre, bpo', False,
  ['call_handling','customer_service','crm_tools','typing','complaint_handling'],
  'In English, introduce yourself and explain how you handle an angry customer.',
  ['A caller is angry about a late delivery. Answer them now.','Which CRM or ticket tools have you used?','How do you stay calm after a difficult call?']),
 ('call_centre_euro','Call centre agent, European language','german call centre, french call centre, italian call centre, spanish call centre, german speaking, french speaking, italian speaking, spanish speaking, german agent, french agent, italian agent, spanish agent', False,
  ['call_handling','customer_service','crm_tools','typing'],
  'In your second language, introduce yourself and say where you learned it.',
  ['In your second language, help a customer who cannot log in to their account.','Explain a delay to a customer in your second language, then in English.','Which certificate or level do you have in your second language?']),
 ('customer_service','Customer service agent, Arabic','customer service, customer care, client services, arabic customer service, support agent', False,
  ['customer_service','complaint_handling','phone_etiquette','crm_tools'],
  'Explain a delivery delay to a customer, calmly and clearly.',
  ['A customer wants to speak to your manager. What do you say?','A customer received the wrong item. Walk us through how you fix it.','Describe the best feedback a customer gave you.']),
 ('telesales','Telesales agent','telesales, tele sales, outbound sales, telemarketing', False,
  ['outbound_sales','negotiation','crm_tools','call_handling'],
  'Sell us any product you like in 45 seconds.',
  ['The customer says "not interested" and wants to hang up. What do you say?','How many calls a day have you made in past jobs, and what was your conversion?','Sell us an insurance or course plan in 30 seconds.']),
 ('real_estate','Real estate sales consultant','real estate, property consultant, property sales, sales consultant, broker', False,
  ['property_sales','site_visits','negotiation','crm_tools'],
  'Pitch a two-bedroom apartment in New Cairo to a young family.',
  ['A buyer says the price is too high. How do you respond?','How do you follow up after a site visit?','Which compounds or projects have you sold?']),
 ('sales_associate','Retail sales associate','sales associate, shop assistant, store assistant, retail, retail sales, sales advisor', False,
  ['retail_sales','upselling','customer_service','visual_merch','inventory'],
  'Show us how you greet a customer and suggest a product.',
  ['A customer is unsure between two products. How do you help?','Tell us about your best sale.','A customer wants to return a used item. What do you say?']),
 ('cashier','Cashier','cashier, till', False,
  ['cash_handling','customer_service','inventory'],
  'Tell us about your cash handling and busiest shift.',
  ['The till is short at the end of your shift. What do you do?','A customer wants a refund without a receipt. What do you say?']),
 ('waiter','Waiter or host','waiter, waitress, server, waiting staff, waitstaff, restaurant host, hostess', False,
  ['food_service','upselling','customer_service','food_safety'],
  'Welcome a table and recommend a dish.',
  ['A table has waited 30 minutes for food. What do you say?','How do you handle a guest with a food allergy?']),
 ('barista','Barista or caf\u00e9 crew','barista, coffee, cafe crew, caf\u00e9 crew, coffee shop', False,
  ['coffee_making','latte_art','cash_handling','customer_service','food_safety'],
  'Tell us your favourite drink to make and how you keep a queue moving.',
  ['A customer says their latte is too cold. What do you do?','Walk us through how you make a flat white.']),
 ('promoter','Promoter or brand ambassador','promoter, sampling, brand ambassador, activation, merchandiser', False,
  ['product_demo','brand_ambassador','public_speaking','social_media'],
  'Stop a passer-by and introduce a new product in 30 seconds.',
  ['Promote our product to a busy shopper in 20 seconds.','Which brands have you promoted before?']),
 ('event_host','Event host or usher','event host, usher, event staff, mc, hostess, conference host, wedding host', False,
  ['event_hosting','public_speaking','guest_relations'],
  'Welcome guests to a conference and direct them to the hall.',
  ['Introduce the next speaker at a conference.','Tell us about the biggest event you have worked at.']),
 ('actor','Actor or actress, model','actor, actress, acting, cast, casting, model, modelling, modeling, fashion model', True,
  ['acting_drama','acting_comedy','improv','voice_over','runway','photo_modelling'],
  'Introduce yourself, then perform a 30 second piece of your choice.',
  ['Read the attached lines as angry, then as calm.','Confirm your availability for the shoot dates.']),
]
langs = [('ar','Arabic'),('en','English'),('fr','French'),('de','German'),('ru','Russian'),('it','Italian'),('es','Spanish'),('hi','Hindi'),('ur','Urdu'),('tl','Tagalog')]
areas = [
 ('cairo','Cairo','Cairo','base.eg',30.0444,31.2357),('new_cairo','New Cairo','Cairo','base.eg',30.0300,31.4700),
 ('maadi','Maadi','Cairo','base.eg',29.9602,31.2569),('heliopolis','Heliopolis','Cairo','base.eg',30.0910,31.3220),
 ('zamalek','Zamalek','Cairo','base.eg',30.0609,31.2197),('nasr_city','Nasr City','Cairo','base.eg',30.0566,31.3301),
 ('downtown_cairo','Downtown Cairo','Cairo','base.eg',30.0478,31.2400),('sheikh_zayed','Sheikh Zayed','Cairo','base.eg',30.0440,30.9760),
 ('october','6th of October','Cairo','base.eg',29.9720,30.9440),('giza','Giza','Cairo','base.eg',30.0131,31.2089),
 ('dubai','Dubai','Dubai','base.ae',25.2048,55.2708),('dubai_marina','Dubai Marina','Dubai','base.ae',25.0805,55.1403),
 ('downtown_dubai','Downtown Dubai','Dubai','base.ae',25.1972,55.2744),('business_bay','Business Bay','Dubai','base.ae',25.1850,55.2650),
 ('jlt','Jumeirah Lakes Towers','Dubai','base.ae',25.0693,55.1413),('deira','Deira','Dubai','base.ae',25.2711,55.3075),
 ('jumeirah','Jumeirah','Dubai','base.ae',25.2048,55.2420),('al_barsha','Al Barsha','Dubai','base.ae',25.1130,55.2000),
 ('difc','DIFC','Dubai','base.ae',25.2117,55.2797),
]
o=['<?xml version="1.0" encoding="utf-8"?>','<!-- Launch catalogue: the 15 Cairo role templates from the product concept v0.3, section 4. Generated by scripts/gen_catalog.py. -->','<odoo noupdate="1">']
for k,(n,kw) in skills.items():
    o.append(f'    <record id="skill_{k}" model="jabjob.skill"><field name="name">{e(n)}</field><field name="keywords">{e(kw)}</field></record>')
for i,(k,n,kw,cast,sk,prompt,qs) in enumerate(roles):
    ids=','.join(f"ref('skill_{s}')" for s in sk)
    o.append(f'    <record id="role_{k}" model="jabjob.role">')
    o.append(f'        <field name="name">{e(n)}</field><field name="sequence">{(i+1)*10}</field>')
    o.append(f'        <field name="keywords">{e(kw)}</field><field name="is_casting" eval="{cast}"/>')
    o.append(f'        <field name="skill_ids" eval="[(6, 0, [{ids}])]"/>')
    o.append(f'        <field name="vesume_prompt">{e(prompt)}</field>')
    o.append('    </record>')
    for j,q in enumerate(qs):
        o.append(f'    <record id="role_{k}_q{j+1}" model="jabjob.role.question"><field name="role_id" ref="role_{k}"/><field name="sequence">{j+1}</field><field name="text">{e(q)}</field></record>')
for i,(c,n) in enumerate(langs):
    o.append(f'    <record id="lang_{c}" model="jabjob.language"><field name="name">{n}</field><field name="code">{c}</field><field name="sequence">{i+1}</field></record>')
for k,n,city,country,lat,lon in areas:
    o.append(f'    <record id="area_{k}" model="jabjob.area"><field name="name">{e(n)}</field><field name="city">{city}</field><field name="country_id" ref="{country}"/><field name="latitude">{lat}</field><field name="longitude">{lon}</field></record>')
o.append('</odoo>')
import os
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'addons/jabjob/data/jabjob_catalog.xml'),'w', encoding='utf-8').write('\n'.join(o)+'\n')

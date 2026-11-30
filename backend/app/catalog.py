# Synthetic planning estimates, not verified prices/specifications. Replace with licensed, dated data before public use.
# Scores city/highway/rough/pillion are manually assigned prototype heuristics, not test results.
BIKES = [
 {'id':'speed400','name':'Triumph Speed 400','style':'roadster','price':290000,'seat':790,'kg':176,'cc':398,'mileage':28,'tank':13,'city':88,'highway':83,'rough':50,'pillion':65},
 {'id':'scrambler400x','name':'Triumph Scrambler 400 X','style':'adventure','price':340000,'seat':835,'kg':185,'cc':398,'mileage':27,'tank':13,'city':76,'highway':84,'rough':79,'pillion':69},
 {'id':'himalayan450','name':'Royal Enfield Himalayan 450','style':'adventure','price':365000,'seat':825,'kg':196,'cc':452,'mileage':26,'tank':17,'city':65,'highway':90,'rough':94,'pillion':85},
 {'id':'classic350','name':'Royal Enfield Classic 350','style':'classic','price':250000,'seat':805,'kg':195,'cc':349,'mileage':35,'tank':13,'city':80,'highway':69,'rough':45,'pillion':80},
 {'id':'meteor350','name':'Royal Enfield Meteor 350','style':'classic','price':265000,'seat':765,'kg':191,'cc':349,'mileage':35,'tank':15,'city':78,'highway':76,'rough':37,'pillion':85},
 {'id':'hunter350','name':'Royal Enfield Hunter 350','style':'roadster','price':205000,'seat':790,'kg':181,'cc':349,'mileage':35,'tank':13,'city':88,'highway':62,'rough':43,'pillion':60},
 {'id':'cb350','name':'Honda CB350','style':'classic','price':260000,'seat':800,'kg':187,'cc':348,'mileage':35,'tank':15,'city':84,'highway':76,'rough':43,'pillion':78},
 {'id':'vstrom250','name':'Suzuki V-Strom SX','style':'adventure','price':265000,'seat':835,'kg':167,'cc':249,'mileage':36,'tank':12,'city':78,'highway':80,'rough':72,'pillion':73},
 {'id':'xpulse','name':'Hero Xpulse 200 4V','style':'adventure','price':180000,'seat':825,'kg':159,'cc':199,'mileage':38,'tank':13,'city':80,'highway':57,'rough':91,'pillion':57},
 {'id':'duke390','name':'KTM 390 Duke','style':'sport','price':370000,'seat':800,'kg':168,'cc':399,'mileage':25,'tank':15,'city':81,'highway':88,'rough':43,'pillion':52},
 {'id':'gixxer250','name':'Suzuki Gixxer 250','style':'sport','price':240000,'seat':800,'kg':156,'cc':249,'mileage':35,'tank':12,'city':87,'highway':76,'rough':44,'pillion':60},
 {'id':'t4','name':'Triumph T4 (illustrative classic concept)','style':'classic','price':350000,'seat':790,'kg':180,'cc':398,'mileage':28,'tank':13,'city':88,'highway':78,'rough':40,'pillion':70},
]
BY_ID = {b['id']:b for b in BIKES}
NOTICE = 'Demo catalog: unverified approximate specifications, prices, mileage and heuristic ratings; not purchase advice. Confirm model, variant, dealer quote and test ride.'

import test from 'node:test';import assert from 'node:assert/strict';import {profileFrom,coordsFrom,money} from '../core.js';
test('default profile and numeric input',()=>{const f=new FormData();f.set('budget_inr','200000');f.set('pillion','true');assert.equal(profileFrom(f).budget_inr,200000);assert.equal(profileFrom(f).pillion,true)});
test('terrain must total 100',()=>{const f=new FormData();f.set('rough','25');assert.throws(()=>profileFrom(f),/100%/)});
test('coordinates optional and all-or-nothing',()=>{const f=new FormData();assert.deepEqual(coordsFrom(f),{});f.set('origin_lat','12');assert.throws(()=>coordsFrom(f),/four/)});
test('money formatting',()=>assert.match(money(350000),/3,50,000/));

import {discoveryRiderFrom,discoveryFrom} from '../core.js';
test('onboarding omits unknown measurements and never accepts typed terrain or mileage',()=>{
  const f=new FormData();f.set('budget_inr','200000');f.set('city','80');f.set('commute_km','99');
  const r=discoveryRiderFrom(f);
  assert.equal(r.height_cm,null);assert.equal(r.weight_kg,null);assert.equal(r.style,'any');
  assert.equal(r.budget_inr,200000);assert.equal(r.terrain_known,false);
  assert.equal(r.city,0);assert.equal(r.commute_km,0);assert.equal(r.route_context,null);
});
test('discovery requires consent and selected destinations, not free-text guesses',()=>{
  const f=new FormData();const home={place_id:'home',label:'Area'};
  assert.throws(()=>discoveryFrom(f,{home}),/Allow Google Maps/);
  f.set('share_locations','on');assert.throws(()=>discoveryFrom(f,{home}),/destination/);
  const req=discoveryFrom(f,{home,weekend:{place_id:'trip',label:'Destination'}});
  assert.equal(req.office,null);assert.equal(req.weekend_trips_per_month,1);
  assert.equal(req.office_days_per_week,5);assert.equal(req.share_locations,true);
});

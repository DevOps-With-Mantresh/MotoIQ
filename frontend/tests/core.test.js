import test from 'node:test';import assert from 'node:assert/strict';import {profileFrom,coordsFrom,money} from '../core.js';
test('default profile and numeric input',()=>{const f=new FormData();f.set('budget_inr','200000');f.set('pillion','true');assert.equal(profileFrom(f).budget_inr,200000);assert.equal(profileFrom(f).pillion,true)});
test('terrain must total 100',()=>{const f=new FormData();f.set('rough','25');assert.throws(()=>profileFrom(f),/100%/)});
test('coordinates optional and all-or-nothing',()=>{const f=new FormData();assert.deepEqual(coordsFrom(f),{});f.set('origin_lat','12');assert.throws(()=>coordsFrom(f),/four/)});
test('money formatting',()=>assert.match(money(350000),/3,50,000/));

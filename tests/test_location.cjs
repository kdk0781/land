const assert=require('node:assert/strict'),L=require('../js/location-core.js');
assert.equal(Math.round(L.distance(37.5,127,37.5,127)),0);assert(L.distance(37.5,127,37.51,127)>1100);assert(L.tiles(37.5,127,2000).length>=4);
const g={type:'Polygon',coordinates:[[[127,37],[128,37],[128,38],[127,38],[127,37]],[[127.2,37.2],[127.8,37.2],[127.8,37.8],[127.2,37.8],[127.2,37.2]]]};
assert(L.contains(g,37.1,127.1));assert(!L.contains(g,37.5,127.5));assert(!L.contains(g,36.9,127.1));
const r=L.nearest([{id:'x',lat:37.5,lon:127},{id:'x',lat:37.5,lon:127},{id:'y',lat:38,lon:128}],37.5,127,1000);assert.equal(r.length,1);assert.deepEqual(L.score({rail:r,bus:null},{rail:2,bus:2},1000),{value:100,coverage:50});assert.equal(L.score({},{rail:2},1000).value,null);
console.log('LOCATION geometry/distance/score tests pass');

// Test the exact program shipped to the browser. Expected triples follow CertsM03M04.lean.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const html = fs.readFileSync("index.html", "utf8");
const source = html.match(/<script id="arithmetic">([\s\S]*?)<\/script>/)[1];
const {blocks, ceiling, residues} = vm.runInNewContext(source + "\n({blocks, ceiling, residues})");
const cases = [[4,17,29],[4,12,20],[4,10,15],[5,18,25],[6,17,21],[7,41,49],[8,20,23]];
assert.deepEqual(JSON.parse(JSON.stringify(blocks)), cases);
for (const [i,[k,a,b]] of cases.entries()) {
  for (let n = 1; n <= 1000000; n++) {
    const r = ceiling(n,i);
    // Removing b-a sites per complete block gives the same result by subtraction.
    const u = r.affine;
    if (r.q*b+r.s!==n || !Number.isInteger(r.q) || r.s<0 || r.s>=b ||
        r.upper!==n-r.q*(b-a) || r.upper<1 || r.upper>u) {
      throw Error("Wrong block count for case "+i+" at "+n);
    }
    if (!(r.k === k && Number.isInteger(u) && u >= 1 && u <= n &&
          b*u <= a*n+b*b && (u===n || b*(u+1)>a*n+b*b))) {
      throw Error("Wrong integer ceiling for case "+i+" at "+n);
    }
  }
}
for (const n of [0,-1,1.5,NaN,Infinity,1000001]) assert.equal(ceiling(n,0),null);
for (const i of [-1,1.5,7]) assert.equal(ceiling(1,i),null);
assert.equal(ceiling(29,0).affine,29);
assert.equal(ceiling(29,0).upper,17);
assert.equal(ceiling(49,5).upper,41);
assert.equal(ceiling(365,0).upper,221);
assert.equal(ceiling(365,3).upper,267);
assert.equal(ceiling(1,0).upper,1);
const S = new Set(residues);
assert.equal(S.size,8);
for (let x=0; x<27; x++) {
  for (let d=1; d<=26; d++) {
    assert.ok(![0,1,2].every(j=>S.has((x+j*d)%27)));
  }
}
assert.ok([0,1,2].every(j=>S.has((j*27)%27)));
console.log("7,000,000 block and affine comparisons, invalid inputs and all 702 nonzero cyclic steps passed.");

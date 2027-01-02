// What scan/see.js sees in the drawn cup, for the Swift test. Usage: node tools/expect_ios.js <620x620 rgba file>
const fs = require("fs"), path = require("path"), scan = path.join(__dirname, "../scan/"), See = require(scan + "see.js"), b = fs.readFileSync(scan + "net.bin");
const net = See.loadNet(b.buffer.slice(b.byteOffset, b.byteOffset + b.length), JSON.parse(fs.readFileSync(scan + "net.json"))), rgba = new Uint8ClampedArray(fs.readFileSync(process.argv[2]));
const map = See.groundMap(rgba), chosen = See.choose(net, map, See.scan(net, map), 0.35, 8), brief = s => ({ x: s.x, y: s.y, side: s.side, flip: s.flip, names: s.candidates.map(c => c.symbol), likeness: +s.likeness.toFixed(5), ...See.place(s, 180) });
console.log(JSON.stringify({ quality: See.quality(rgba), chosen: chosen.map(brief), asked: See.wonder(net, map, chosen, 5).map(brief) }, null, 1));

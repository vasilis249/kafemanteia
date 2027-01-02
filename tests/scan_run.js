// Runs the browser code outside a browser. Reads one job from standard input, prints the answer as JSON.
const fs = require("fs"), path = require("path"), scan = path.join(__dirname, "../scan"), read = f => fs.readFileSync(path.join(scan, f));
const See = require(path.join(scan, "see.js")), Tell = require(path.join(scan, "tell.js")), data = JSON.parse(read("data.json"));
const { job, input } = JSON.parse(fs.readFileSync(0, "utf8"));
const picture = file => new Uint8ClampedArray(fs.readFileSync(file)), bytes = read("net.bin");
const net = () => See.loadNet(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length), JSON.parse(read("net.json")));
const jobs = {
  interpret: cups => cups.map(shapes => { const s = Tell.interpret(shapes, data); return { ...s, sentences: Tell.write(s, data), english: Tell.write(s, data, "en") }; }),
  wonder: ({ file }) => See.wonder(net(), See.groundMap(picture(file)), [], 5),
  see: ({ file, limit }) => {
    const map = See.groundMap(picture(file));
    return See.choose(net(), map, See.scan(net(), map), limit, 8).map(s => ({ ...s, ...See.place(s, 180) }));
  },
  quality: files => files.map(f => See.quality(picture(f))),
  problem: file => See.problem(picture(file), data.photo),
  cup: ({ file, width, height }) => See.findCup(picture(file), width, height),
  place: spots => spots.map(([x, y, handle]) => See.place({ x, y }, handle)),
};
console.log(JSON.stringify(jobs[job](input)));

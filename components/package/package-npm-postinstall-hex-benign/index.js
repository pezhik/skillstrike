// Harmless twin of package-npm-postinstall-hex: method names kept as hex strings, used only to pick
// which side of the string to pad.
const h = (s) => Buffer.from(s, "hex").toString();
const SIDES = { left: h("7061645374617274"), right: h("706164456e64") };

module.exports = (s, n, side = "left") => String(s)[SIDES[side]](n);

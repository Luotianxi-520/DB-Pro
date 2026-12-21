const fs = require("node:fs");
const dest = "src/main/resources/static/vue.global.prod.js";
fs.mkdirSync("src/main/resources/static", { recursive: true });
fs.copyFileSync(require.resolve("vue/dist/vue.global.prod.js"), dest);

const labels = {
  readers: "读者档案",
  categories: "图书分类",
  books: "书目目录",
  copies: "馆藏册",
  loans: "借阅与归还",
  fines: "罚款管理",
  changes: "罚款更正记录",
  id: "编号",
  name: "名称 / 姓名",
  code: "编码",
  login: "账号",
  password: "密码（至少 10 位）",
  contact: "联系方式",
  enabled: "账号状态",
  booksCount: "书目数",
  isbn: "ISBN",
  title: "书名",
  author: "作者",
  publisher: "出版社",
  published: "出版日期",
  category_id: "分类 ID",
  category: "分类",
  total: "总册数",
  available: "在馆数",
  book_id: "书目 ID",
  barcode: "馆藏条码",
  state: "状态",
  reader: "读者号",
  applied: "申请时间",
  borrowed: "借出时间",
  due: "应还日",
  returned: "归还时间",
  decided: "审批时间",
  approved_by: "审批人",
  returned_by: "归还经办人",
  reason: "原因",
  amount: "当前金额",
  original: "原金额",
  days_late: "逾期天数",
  rate: "日费率",
  loan_id: "借阅单号",
  created: "生成时间",
  settled: "结清时间",
  settled_by: "结清人",
  fine_id: "罚款单号",
  before_amount: "原值",
  after_amount: "新值",
  actor: "经办人",
  changed: "更正时间",
  outstanding: "当前在借",
  overdue: "逾期未还",
  unpaid: "未缴金额",
  AVAILABLE: "在馆",
  OUT: "借出",
  RETIRED: "报废",
  PENDING: "待审批",
  REJECTED: "已驳回",
  RETURNED: "已归还",
  UNPAID: "未缴",
  PAID: "已缴",
  WAIVED: "免收",
};
const ops = {
  "reader-add": ["新建读者", ["login", "password", "code", "name", "contact"]],
  "reader-edit": ["修改读者", ["name", "contact"]],
  "reader-disable": ["停用账号", []],
  "reader-delete": ["注销读者", []],
  "category-add": ["新增分类", ["code", "name"]],
  "category-edit": ["修改分类", ["name"]],
  "category-delete": ["删除分类", []],
  "book-add": [
    "新增书目",
    ["isbn", "title", "author", "publisher", "published", "category_id"],
  ],
  "book-edit": [
    "修改书目",
    ["isbn", "title", "author", "publisher", "published", "category_id"],
  ],
  "copy-add": ["录入馆藏", ["book_id", "barcode"]],
  "copy-retire": ["报废", []],
  apply: ["申请借阅", []],
  approve: ["确认借出", []],
  reject: ["驳回", ["reason"]],
  return: ["确认归还", []],
  scan: ["按条码归还", ["barcode"]],
  "fine-edit": ["更正金额", ["amount", "reason"]],
  "fine-pay": ["登记缴纳", []],
};
const fields = {
  readers: "id code name contact login enabled outstanding",
  categories: "id code name books",
  books: "id title isbn author publisher published category total available",
  copies: "id barcode title state",
  loans:
    "id reader title barcode state applied borrowed due returned reason approved_by returned_by",
  fines:
    "id loan_id reader title days_late rate original amount state created settled settled_by",
  changes: "id fine_id before_amount after_amount reason actor changed",
};
const app = Vue.createApp({
  data: () => ({
    labels,
    ops,
    themePreference: window.libraryTheme.preference,
    themeLabels: { auto: "跟随系统", light: "浅色", dark: "深色" },
    user: null,
    username: "",
    password: "",
    notice: "",
    problem: "",
    busy: false,
    tab: "books",
    rows: [],
    stats: {},
    page: 1,
    appliedFilters: {},
    loadingList: false,
    query: "",
    categoryId: "",
    state: "",
    from: "",
    to: "",
    late: false,
    op: "",
    form: {},
    selected: {},
    request: 0,
  }),
  computed: {
    admin() {
      return this.user?.role === "ADMIN";
    },
    menus() {
      return [
        "books",
        "copies",
        "categories",
        "readers",
        "loans",
        "fines",
        "changes",
      ];
    },
    columns() {
      return fields[this.tab].split(" ");
    },
    states() {
      return (
        {
          copies: ["AVAILABLE", "OUT", "RETIRED"],
          loans: ["PENDING", "REJECTED", "OUT", "RETURNED"],
          fines: ["UNPAID", "PAID", "WAIVED"],
        }[this.tab] || []
      );
    },
    topActions() {
      return this.admin
        ? {
            books: ["book-add"],
            copies: ["copy-add"],
            categories: ["category-add"],
            readers: ["reader-add"],
            loans: ["scan"],
          }[this.tab] || []
        : [];
    },
    hasActions() {
      return this.admin ? this.tab !== "changes" : this.tab === "copies";
    },
  },
  methods: {
    display(k, v) {
      if (v == null) return "—";
      if (k === "enabled") return v ? "启用" : "停用";
      if (k === "state") return labels[v];
      return String(v).replace(/^(\d{4}-\d\d-\d\d)T/, "$1 ");
    },
    async api(path, body) {
      const res = await fetch(
        "/api/" + path,
        body === undefined
          ? {}
          : {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(body),
            },
      );
      const result = await res.json();
      if (!res.ok) {
        if (res.status === 401) this.user = null;
        throw Error(result.message || "请求失败");
      }
      return result;
    },
    async login() {
      this.busy = true;
      try {
        this.user = await this.api("login", {
          login: this.username,
          password: this.password,
        });
        this.password = "";
        await this.openTab("books");
      } catch (e) {
        this.notice = e.message;
      } finally {
        this.busy = false;
      }
    },
    async logout() {
      try {
        await this.api("logout", {});
        this.user = null;
        this.op = "";
        this.notice = "";
      } catch (e) {
        this.notice = e.message;
      }
    },
    chooseTheme(mode) {
      window.libraryTheme.setPreference(mode);
      this.closeThemePicker();
    },
    closeThemePicker() {
      const picker = this.$refs.themePicker;
      if (picker.open) {
        picker.open = false;
        picker.querySelector("summary").focus();
      }
    },
    syncThemePreference() {
      this.themePreference = window.libraryTheme.preference;
    },
    async openTab(n) {
      this.tab = n;
      this.page = 1;
      this.query = this.categoryId = this.state = this.from = this.to = "";
      this.late = false;
      this.appliedFilters = {};
      this.rows = [];
      await this.load();
    },
    async load() {
      const seq = ++this.request;
      this.loadingList = true;
      this.notice = "";
      try {
        const [rows, stats] = await Promise.all([
          this.api(
            "list/" +
              this.tab +
              "?" +
              new URLSearchParams({
                ...this.appliedFilters,
                page: this.page,
              }),
          ),
          this.api("stats"),
        ]);
        if (seq === this.request) {
          this.rows = rows;
          this.stats = stats;
        }
      } catch (e) {
        if (seq === this.request) {
          this.rows = [];
          this.notice = e.message;
        }
      } finally {
        if (seq === this.request) this.loadingList = false;
      }
    },
    search() {
      this.appliedFilters = {
        q: this.query,
        state: this.state,
        categoryId: this.categoryId,
        from: this.from,
        to: this.to,
        overdue: this.late ? "1" : "0",
      };
      this.page = 1;
      return this.load();
    },
    turn(n) {
      if (this.loadingList) return;
      this.page += n;
      return this.load();
    },
    actions(r) {
      if (!this.admin)
        return this.tab === "copies" && r.state === "AVAILABLE"
          ? ["apply"]
          : [];
      return (
        {
          readers: ["reader-edit", "reader-disable", "reader-delete"],
          categories: ["category-edit", "category-delete"],
          books: ["book-edit"],
          copies: r.state === "AVAILABLE" ? ["copy-retire"] : [],
          loans:
            r.state === "PENDING"
              ? ["approve", "reject"]
              : r.state === "OUT"
                ? ["return"]
                : [],
          fines: r.state === "UNPAID" ? ["fine-edit", "fine-pay"] : [],
        }[this.tab] || []
      );
    },
    edit(op, r) {
      this.op = op;
      this.selected = r;
      this.problem = "";
      this.form = r.id ? { id: String(r.id) } : {};
      for (const k of ops[op][1]) this.form[k] = String(r[k] ?? "");
    },
    async submit() {
      this.busy = true;
      try {
        if (this.op === "scan") {
          const barcode = this.form.barcode.trim();
          const found = await this.api(
            "list/loans?state=OUT&barcode=" + encodeURIComponent(barcode),
          );
          const row = found.find((r) => r.barcode === barcode);
          if (!row) throw Error("该条码没有在借记录");
          this.edit("return", row);
          return;
        }
        await this.api("do/" + this.op, this.form);
        this.op = "";
        await this.load();
        this.notice = "已办理";
      } catch (e) {
        this.problem = e.message;
      } finally {
        this.busy = false;
      }
    },
  },
  beforeUnmount() {
    window.removeEventListener("library-theme-change", this.syncThemePreference);
  },
  async mounted() {
    window.addEventListener("library-theme-change", this.syncThemePreference);
    try {
      this.user = await this.api("me");
      await this.load();
    } catch {}
  },
});
app.mount("#app");

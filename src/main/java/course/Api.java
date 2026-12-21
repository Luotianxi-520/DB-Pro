package course;

import jakarta.servlet.http.*;
import java.math.BigDecimal;
import java.time.*;
import java.util.*;
import org.springframework.dao.*;
import org.springframework.http.*;
import org.springframework.jdbc.UncategorizedSQLException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.transaction.annotation.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api")
public class Api {
  final JdbcTemplate db;
  final BCryptPasswordEncoder passwords;
  static final ZoneId ZONE = ZoneId.of("Asia/Shanghai");

  public Api(JdbcTemplate db, BCryptPasswordEncoder passwords) {
    this.db = db;
    this.passwords = passwords;
  }

  static ResponseStatusException error(int status, String msg) {
    return new ResponseStatusException(HttpStatus.valueOf(status), msg);
  }

  static String str(Map<String, String> b, String k, int limit) {
    String s = b.getOrDefault(k, "").strip();
    if (s.isEmpty() || s.length() > limit) throw error(400, "请检查字段 " + k);
    return s;
  }

  static long id(Map<String, String> b, String k) {
    try {
      long n = Long.parseLong(b.get(k));
      if (n > 0) return n;
    } catch (RuntimeException ignored) {
    }
    throw error(400, "无效编号 " + k);
  }

  Map<String, Object> one(String q, Object... args) {
    var rows = db.queryForList(q, args);
    if (rows.isEmpty()) throw error(404, "记录不存在");
    return rows.get(0);
  }

  int count(String q, Object... args) {
    return db.queryForObject(q, Integer.class, args);
  }

  long last() {
    return db.queryForObject("select last_insert_id()", Long.class);
  }

  record User(long id, String role, String login) {
    boolean admin() {
      return "ADMIN".equals(role);
    }
  }

  User user(HttpServletRequest r) {
    var s = r.getSession(false);
    if (s == null || s.getAttribute("uid") == null) throw error(401, "请先登录");
    long uid = (long) s.getAttribute("uid");
    var rows = db.queryForList("select role,login from account where id=? and enabled=1", uid);
    if (rows.isEmpty()) {
      s.invalidate();
      throw error(401, "账号已停用");
    }
    return new User(uid, "" + rows.get(0).get("role"), "" + rows.get(0).get("login"));
  }

  static void admin(User u) {
    if (!u.admin()) throw error(403, "需要管理员权限");
  }

  @PostMapping(value = "/login", consumes = "application/json")
  User login(@RequestBody Map<String, String> b, HttpServletRequest r) {
    var rows =
        db.queryForList(
            "select id,hash from account where login=? and enabled=1", str(b, "login", 64));
    if (rows.isEmpty()
        || !passwords.matches(b.getOrDefault("password", ""), "" + rows.get(0).get("hash")))
      throw error(401, "账号或密码无效");
    var old = r.getSession(false);
    if (old != null) old.invalidate();
    r.getSession().setAttribute("uid", ((Number) rows.get(0).get("id")).longValue());
    return user(r);
  }

  @GetMapping("/me")
  User me(HttpServletRequest r) {
    return user(r);
  }

  @PostMapping(value = "/logout", consumes = "application/json")
  Map<String, Boolean> logout(HttpServletRequest r) {
    var s = r.getSession(false);
    if (s != null) s.invalidate();
    return Map.of("ok", true);
  }

  @GetMapping("/list/{kind}")
  List<Map<String, Object>> list(
      @PathVariable String kind, @RequestParam Map<String, String> p, HttpServletRequest r) {
    User u = user(r);
    var args = new ArrayList<Object>();
    String q;
    String filter;
    String sort = "id desc";
    String extra = "";
    switch (kind) {
      case "readers" -> {
        q =
            "select r.id,r.code,r.name,r.contact,a.login,a.enabled,(select count(*) from loan l"
                + " where l.reader_id=r.id and l.state='OUT') outstanding from reader r join"
                + " account a on a.id=r.id";
        filter = "concat_ws(' ',r.code,r.name,a.login)";
        if (!u.admin()) {
          extra += " and r.id=?";
          args.add(u.id);
        }
      }
      case "categories" -> {
        q =
            "select c.id,c.code,c.name,(select count(*) from book b where b.category_id=c.id) books"
                + " from category c";
        filter = "concat_ws(' ',c.code,c.name)";
      }
      case "books" -> {
        q =
            "select b.*,c.name category,(select count(*) from copy x where x.book_id=b.id and"
                + " x.state<>'RETIRED') total,(select count(*) from copy x where x.book_id=b.id and"
                + " x.state='AVAILABLE') available from book b join category c on"
                + " c.id=b.category_id";
        filter = "concat_ws(' ',b.title,b.author,b.isbn,c.name)";
      }
      case "copies" -> {
        q =
            "select x.id,x.barcode,x.state,b.title,b.id book_id from copy x join book b on"
                + " b.id=x.book_id";
        filter = "concat_ws(' ',x.barcode,b.title)";
      }
      case "loans" -> {
        q =
            "select l.id,r.code"
                + " reader,r.name,b.title,x.barcode,l.state,l.applied,l.decided,l.reason,l.borrowed,l.due,l.returned,l.approved_by,l.returned_by"
                + " from loan l join reader r on r.id=l.reader_id join copy x on x.id=l.copy_id"
                + " join book b on b.id=x.book_id";
        filter = "concat_ws(' ',l.id,r.code,r.name,b.title,x.barcode)";
        if (!u.admin()) {
          extra += " and l.reader_id=?";
          args.add(u.id);
        }
        if ("1".equals(p.get("overdue"))) {
          extra += " and l.state='OUT' and l.due<?";
          args.add(LocalDate.now(ZONE));
        }
        if (!p.getOrDefault("barcode", "").isBlank()) {
          extra += " and x.barcode=?";
          args.add(p.get("barcode"));
        }
        for (String k : List.of("from", "to"))
          if (!p.getOrDefault(k, "").isBlank()) {
            extra +=
                " and l.applied " + (k.equals("from") ? ">= ?" : "< date_add(?,interval 1 day)");
            args.add(date(p.get(k)));
          }
      }
      case "fines", "changes" -> {
        boolean changes = kind.equals("changes");
        q =
            (changes
                    ? "select"
                          + " h.id,h.fine_id,h.before_amount,h.after_amount,h.reason,h.actor,h.changed"
                    : "select f.*,r.code reader,b.title")
                + " from fine f join loan l on l.id=f.loan_id join reader r on r.id=l.reader_id"
                + " join copy x on x.id=l.copy_id join book b on b.id=x.book_id"
                + (changes ? " join fine_change h on h.fine_id=f.id" : "");
        filter = "concat_ws(' ',f.id,l.id,r.code,b.title)";
        if (!u.admin()) {
          extra += " and l.reader_id=?";
          args.add(u.id);
        }
      }
      default -> throw error(404, "列表不存在");
    }
    if (p.containsKey("readerId")) {
      long target = id(p, "readerId");
      if (!u.admin() && target != u.id) throw error(403, "仅可查看本人数据");
      if (kind.equals("readers")) {
        extra += " and r.id=?";
        args.add(target);
      }
    }
    if (!p.getOrDefault("state", "").isBlank()
        && List.of("copies", "loans", "fines").contains(kind)) {
      extra += " and " + Map.of("copies", "x", "loans", "l", "fines", "f").get(kind) + ".state=?";
      args.add(p.get("state"));
    }
    if (!p.getOrDefault("categoryId", "").isBlank() && kind.equals("books")) {
      extra += " and b.category_id=?";
      args.add(id(p, "categoryId"));
    }
    if (!p.getOrDefault("q", "").isBlank()) {
      extra += " and " + filter + " like ?";
      args.add("%" + p.get("q") + "%");
    }
    long page = p.containsKey("page") ? id(p, "page") : 1;
    if (page > 1000000) throw error(400, "页码过大");
    args.add((page - 1) * 20);
    return db.queryForList(
        q + " where 1=1" + extra + " order by " + sort + " limit 20 offset ?", args.toArray());
  }

  static LocalDate date(String s) {
    try {
      return LocalDate.parse(s);
    } catch (RuntimeException ex) {
      throw error(400, "日期格式应为 YYYY-MM-DD");
    }
  }

  @GetMapping("/stats")
  Map<String, Object> stats(HttpServletRequest r) {
    User u = user(r);
    return one(
        "select (select count(*) from loan where state='OUT' and (? or reader_id=?))"
            + " outstanding,(select count(*) from loan where state='OUT' and due<? and (? or"
            + " reader_id=?)) overdue,(select coalesce(sum(f.amount),0) from fine f join loan l on"
            + " l.id=f.loan_id where f.state='UNPAID' and (? or l.reader_id=?)) unpaid",
        u.admin(),
        u.id,
        LocalDate.now(ZONE),
        u.admin(),
        u.id,
        u.admin(),
        u.id);
  }

  @Transactional(isolation = Isolation.READ_COMMITTED)
  @PostMapping(value = "/do/{op}", consumes = "application/json")
  Map<String, Object> action(
      @PathVariable String op, @RequestBody Map<String, String> b, HttpServletRequest r) {
    User u = user(r);
    if (!op.equals("apply")) admin(u);
    long key = b.containsKey("id") ? id(b, "id") : 0;
    LocalDateTime now = LocalDateTime.now(ZONE).withNano(0);
    switch (op) {
      case "reader-add" -> {
        String pw = str(b, "password", 64);
        if (pw.length() < 10 || pw.getBytes(java.nio.charset.StandardCharsets.UTF_8).length > 72)
          throw error(400, "密码至少10字符，最长72字节");
        db.update(
            "insert into account(login,hash,role) values(?,?,'READER')",
            str(b, "login", 64),
            passwords.encode(pw));
        key = last();
        db.update(
            "insert into reader(id,code,name,contact) values(?,?,?,?)",
            key,
            str(b, "code", 64),
            str(b, "name", 100),
            b.getOrDefault("contact", ""));
      }
      case "reader-edit", "reader-disable", "reader-delete" -> {
        one("select id from reader where id=? for update", key);
        if (op.equals("reader-edit"))
          db.update(
              "update reader set name=?,contact=? where id=?",
              str(b, "name", 100),
              b.getOrDefault("contact", ""),
              key);
        else {
          if (op.equals("reader-delete")) {
            if (count(
                        "select count(*) from loan where reader_id=? and state in"
                            + " ('PENDING','OUT')",
                        key)
                    > 0
                || count(
                        "select count(*) from fine f join loan l on l.id=f.loan_id where"
                            + " l.reader_id=? and f.state='UNPAID'",
                        key)
                    > 0) throw error(409, "请先处理待审、在借和未缴记录");
            if (count("select count(*) from loan where reader_id=?", key) == 0) {
              db.update("delete from account where id=?", key);
              break;
            }
          }
          db.update("update account set enabled=0 where id=?", key);
        }
      }
      case "category-add" -> {
        db.update(
            "insert into category(code,name) values(?,?)", str(b, "code", 64), str(b, "name", 100));
        key = last();
      }
      case "category-edit", "category-delete" -> {
        one("select id from category where id=? for update", key);
        if (op.endsWith("edit"))
          db.update("update category set name=? where id=?", str(b, "name", 100), key);
        else db.update("delete from category where id=?", key);
      }
      case "book-add", "book-edit" -> {
        Object[] values = {
          str(b, "isbn", 32),
          str(b, "title", 160),
          str(b, "author", 120),
          str(b, "publisher", 120),
          b.getOrDefault("published", "").isEmpty() ? null : date(b.get("published")),
          id(b, "category_id")
        };
        if (op.endsWith("add")) {
          db.update(
              "insert into book(isbn,title,author,publisher,published,category_id)"
                  + " values(?,?,?,?,?,?)",
              values);
          key = last();
        } else {
          one("select id from book where id=? for update", key);
          var a = new ArrayList<Object>(Arrays.asList(values));
          a.add(key);
          db.update(
              "update book set isbn=?,title=?,author=?,publisher=?,published=?,category_id=? where"
                  + " id=?",
              a.toArray());
        }
      }
      case "copy-add" -> {
        db.update(
            "insert into copy(barcode,book_id) values(?,?)",
            str(b, "barcode", 64),
            id(b, "book_id"));
        key = last();
      }
      case "copy-retire" -> {
        if (db.update("update copy set state='RETIRED' where id=? and state='AVAILABLE'", key) != 1)
          throw error(409, "仅在馆册可报废");
      }
      case "apply" -> {
        if (u.admin()) throw error(403, "请以读者身份申请");
        one("select id from reader where id=? for update", u.id);
        enabled(u.id);
        if (!"AVAILABLE"
            .equals(one("select state from copy where id=? for update", key).get("state")))
          throw error(409, "该册当前不可借");
        db.update("insert into loan(reader_id,copy_id,applied) values(?,?,?)", u.id, key, now);
        key = last();
      }
      case "approve", "reject" -> {
        var l = one("select * from loan where id=? for update", key);
        if (!"PENDING".equals(l.get("state"))) throw error(409, "申请已处理");
        if (op.equals("reject"))
          db.update(
              "update loan set state='REJECTED',reason=?,approved_by=?,decided=? where id=?",
              str(b, "reason", 240),
              u.id,
              now,
              key);
        else {
          Object rid = l.get("reader_id");
          one("select id from reader where id=? for update", rid);
          enabled(rid);
          if (count("select count(*) from loan where reader_id=? and state='OUT'", rid) >= 5)
            throw error(409, "已达5册上限");
          if (db.update(
                  "update copy set state='OUT' where id=? and state='AVAILABLE'", l.get("copy_id"))
              != 1) throw error(409, "该册已借出或报废");
          db.update(
              "update loan set state='OUT',approved_by=?,decided=?,borrowed=?,due=? where id=?",
              u.id,
              now,
              now,
              now.toLocalDate().plusDays(30),
              key);
        }
      }
      case "return" -> {
        if (key == 0)
          key =
              ((Number)
                      one(
                              "select l.id from loan l join copy x on x.id=l.copy_id where"
                                  + " x.barcode=? and l.state='OUT'",
                              str(b, "barcode", 64))
                          .get("id"))
                  .longValue();
        var l =
            one(
                "select copy_id,state,cast(due as char) due_day from loan where id=? for update",
                key);
        if (!"OUT".equals(l.get("state"))) throw error(409, "该单当前不在借");
        db.update(
            "update loan set state='RETURNED',returned=?,returned_by=? where id=?", now, u.id, key);
        if (db.update(
                "update copy set state='AVAILABLE' where id=? and state='OUT'", l.get("copy_id"))
            != 1) throw error(409, "馆藏状态不一致");
        long days =
            java.time.temporal.ChronoUnit.DAYS.between(
                date("" + l.get("due_day")), now.toLocalDate());
        if (days > 0) {
          var amount = BigDecimal.valueOf(days).multiply(new BigDecimal("0.50"));
          db.update(
              "insert into fine(loan_id,days_late,rate,original,amount,created)"
                  + " values(?,?,0.50,?,?,?)",
              key,
              days,
              amount,
              amount,
              now);
        }
      }
      case "fine-pay", "fine-edit" -> {
        var f = one("select state,amount from fine where id=? for update", key);
        if (!"UNPAID".equals(f.get("state"))) throw error(409, "罚款已结清");
        if (op.equals("fine-pay"))
          db.update(
              "update fine set state='PAID',settled=?,settled_by=? where id=?", now, u.id, key);
        else {
          String v = str(b, "amount", 16);
          if (!v.matches("[0-9]{1,10}([.][0-9]{1,2})?")) throw error(400, "金额须为非负数，最多两位小数");
          BigDecimal a = new BigDecimal(v);
          String why = str(b, "reason", 240);
          db.update(
              "insert into fine_change(fine_id,before_amount,after_amount,reason,actor,changed)"
                  + " values(?,?,?,?,?,?)",
              key,
              f.get("amount"),
              a,
              why,
              u.id,
              now);
          db.update("update fine set amount=? where id=?", a, key);
          if (a.signum() == 0)
            db.update(
                "update fine set state='WAIVED',settled=?,settled_by=? where id=?", now, u.id, key);
        }
      }
      default -> throw error(404, "操作不存在");
    }
    return Map.of("id", key, "ok", true);
  }

  void enabled(Object id) {
    if (count("select count(*) from account where id=? and enabled=1", id) == 0)
      throw error(409, "账号已停用");
  }

  @ExceptionHandler(ResponseStatusException.class)
  ResponseEntity<?> failure(ResponseStatusException e) {
    return ResponseEntity.status(e.getStatusCode()).body(Map.of("message", e.getReason()));
  }

  @ExceptionHandler(DataIntegrityViolationException.class)
  ResponseEntity<?> conflict() {
    return ResponseEntity.status(409).body(Map.of("message", "编号重复、存在业务引用或字段值超出限制"));
  }

  @ExceptionHandler(UncategorizedSQLException.class)
  ResponseEntity<?> sqlFailure(UncategorizedSQLException e) {
    if (e.getSQLException().getErrorCode() == 3819)
      return ResponseEntity.status(409).body(Map.of("message", "数据约束未通过，操作已回滚"));
    throw e;
  }

  @ExceptionHandler(ConcurrencyFailureException.class)
  ResponseEntity<?> concurrent() {
    return ResponseEntity.status(409).body(Map.of("message", "记录正在办理，请刷新后重试"));
  }
}

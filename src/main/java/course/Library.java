package course;

import org.springframework.beans.factory.InitializingBean;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.sql.init.dependency.DependsOnDatabaseInitialization;
import org.springframework.core.env.Environment;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;

@SpringBootApplication
public class Library {
  public static void main(String[] args) {
    SpringApplication.run(Library.class, args);
  }

  @Bean
  BCryptPasswordEncoder passwords() {
    return new BCryptPasswordEncoder();
  }

  @Bean
  @DependsOnDatabaseInitialization
  InitializingBean bootstrap(JdbcTemplate db, BCryptPasswordEncoder enc, Environment env) {
    return () -> {
      String[] profiles = env.getActiveProfiles();
      boolean demo = profiles.length == 1 && "demo".equals(profiles[0]);
      String demoPassword = "123456";
      var hashes = db.queryForList(
          "select hash from account where login='admin' and role='ADMIN'", String.class);
      if (!hashes.isEmpty()) {
        String hash = hashes.get(0);
        if (enc.matches(demoPassword, hash)) {
          if (!demo) throw new IllegalStateException("演示库只能在独立 demo 配置下使用");
          return;
        }
        // Only migrate a previous generated password from this local installation.
        String previous = System.getenv("LIBRARY_LEGACY_ADMIN");
        if (demo && previous != null && enc.matches(previous, hash)) {
          db.update("update account set hash=? where login='admin' and role='ADMIN' and hash=?",
              enc.encode(demoPassword), hash);
        }
        return;
      }
      if (db.queryForObject("select count(*) from account where role='ADMIN'", Integer.class) > 0)
        return;
      String password = demo ? demoPassword : System.getenv("ADMIN_PASSWORD");
      if (password == null || (!demo && password.length() < 10))
        throw new IllegalStateException("首次启动须设置 ADMIN_PASSWORD（至少10位）");
      db.update("insert into account(login,hash,role) values(?,?,'ADMIN')",
          "admin", enc.encode(password));
    };
  }
}

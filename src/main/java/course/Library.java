package course;

import org.springframework.boot.*;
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
  ApplicationRunner bootstrap(JdbcTemplate db, BCryptPasswordEncoder enc) {
    return args -> {
      if (db.queryForObject("select count(*) from account where role='ADMIN'", Integer.class)
          == 0) {
        String p = System.getenv("ADMIN_PASSWORD");
        if (p == null || p.length() < 10)
          throw new IllegalStateException("首次启动须设置 ADMIN_PASSWORD（至少10位）");
        db.update(
            "insert into account(login,hash,role) values(?,?,'ADMIN')", "admin", enc.encode(p));
      }
    };
  }
}

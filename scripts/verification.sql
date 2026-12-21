-- Run as the course database user in library_course after the demo flow.
SELECT r.code, a.login, a.enabled,
       (SELECT COUNT(*) FROM loan l WHERE l.reader_id=r.id AND l.state='OUT') AS outstanding
FROM reader r JOIN account a ON a.id=r.id ORDER BY r.code;

SELECT b.title, x.barcode, x.state, l.id AS active_loan
FROM copy x JOIN book b ON b.id=x.book_id
LEFT JOIN loan l ON l.copy_id=x.id AND l.state='OUT' ORDER BY x.barcode;

SELECT l.id, r.code, x.barcode, l.state, l.borrowed, l.due, l.returned,
       f.days_late, f.rate, f.original, f.amount, f.state AS fine_state
FROM loan l JOIN reader r ON r.id=l.reader_id JOIN copy x ON x.id=l.copy_id
LEFT JOIN fine f ON f.loan_id=l.id ORDER BY l.id DESC LIMIT 20;

SELECT h.fine_id, h.before_amount, h.after_amount, h.reason, a.login, h.changed
FROM fine_change h JOIN account a ON a.id=h.actor ORDER BY h.id DESC LIMIT 20;

-- Both integrity queries should return no rows.
SELECT reader_id FROM loan WHERE state='OUT' GROUP BY reader_id HAVING COUNT(*)>5;
SELECT x.barcode FROM copy x WHERE (x.state='OUT') <>
       EXISTS(SELECT 1 FROM loan l WHERE l.copy_id=x.id AND l.state='OUT');

-- PostgreSQL minute buckets. Missing values count toward total only.
SELECT device, date_trunc('minute', to_timestamp(ts)) AS minute,
 count(*) AS total, count(value) AS valid, avg(value) AS mean,
 stddev_samp(value) AS deviation, max(value) AS peak
FROM samples WHERE ts >= extract(epoch FROM now() - interval '1 hour')
GROUP BY device, minute ORDER BY minute DESC, device;

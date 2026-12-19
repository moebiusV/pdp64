#!/bin/sh
# history-extract.sh: write one text file per conversation that bears on the
# history of the pdp64, from a chronicle database, for docs/history.md.
# Usage: history-extract.sh CHRONICLE-DB OUTDIR
# The database is only read.  Each file holds the conversation's title and,
# in order, every message of the user in full and the other side's messages
# cut to 1500 characters.
set -eu
[ $# -eq 2 ] || { echo "usage: $0 CHRONICLE-DB OUTDIR" >&2; exit 2; }
db=$1 out=$2
[ -r "$db" ] || { echo "$0: cannot read $db" >&2; exit 1; }
mkdir -p "$out"
words="'%pdp64%','%pdp-64%','%pdp-11%','%pdp11%','%c64%','%commodore%','%11/64%'"
cond=
for w in $(echo "$words" | tr , ' '); do
	cond="$cond${cond:+ or }m.content like $w"
done
# threads where the user (not only the other side) wrote one of the words
sqlite3 -readonly -separator '	' "$db" "
select t.id, p.name, substr(t.created_at,1,10) from threads t
join platforms p on p.id=t.platform_id
where t.created_at >= '2025-09' and exists (select 1 from messages m
 where m.thread_id=t.id and m.role='user' and ($cond))
order by t.created_at" |
while IFS='	' read -r id plat day; do
	f="$out/$day-$plat-$id.txt"
	sqlite3 -readonly "$db" "
	select 'TITLE: '||replace(title,char(10),' ') from threads where id=$id;
	select char(10)||'=== '||upper(role)||' '||substr(created_at,1,16)||char(10)||
	 case when role='user' then substr(content,1,6000)
	 else substr(content,1,1500) end
	from messages where thread_id=$id and role in ('user','assistant')
	 and length(content)>0 order by sequence_num" > "$f"
done

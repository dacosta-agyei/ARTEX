#!/bin/sh
# Run ARTEX's Go checks on a branch the way upstream CI does, with no Go
# toolchain on the host: a throwaway PostgreSQL and a Go container.
#
#   susuka/verify.sh [branch]     default: the current branch
#
# Tests the COMMITTED state of the branch, not uncommitted edits. Covers
# scripts/verify.sh --go-only as a non-root user, then upstream CI's separate
# root tests. The web console checks are not run here.
set -eu

cd "$(dirname "$0")/.."
branch=${1:-$(git rev-parse --abbrev-ref HEAD)}
go_version=$(awk '$1 == "go" { print $2; exit }' go.mod)
net=artex-verify-$$
db=artex-verify-db-$$

cleanup() {
	docker rm -f "$db" >/dev/null 2>&1 || true
	docker network rm "$net" >/dev/null 2>&1 || true
}
trap cleanup EXIT INT TERM

# Test-only credentials for a database that publishes no port and is deleted on exit.
docker network create "$net" >/dev/null
docker run -d --name "$db" --network "$net" \
	-e POSTGRES_USER=artex -e POSTGRES_PASSWORD=testpass -e POSTGRES_DB=artextest \
	postgres:16-alpine >/dev/null
i=0
until docker exec "$db" pg_isready -q -h 127.0.0.1 -U artex -d artextest; do
	i=$((i + 1))
	[ "$i" -lt 60 ] || { echo "test database did not start" >&2; exit 1; }
	sleep 1
done

docker run --rm --network "$net" --memory 3g --cpus 6 \
	-v "$PWD/.git:/src.git:ro" \
	-e BRANCH="$branch" \
	-e DSN="postgres://artex:testpass@$db:5432/artextest?sslmode=disable" \
	"golang:$go_version-bookworm" bash -c '
		set -u
		git -c safe.directory=/src.git clone -q --branch "$BRANCH" /src.git /work || exit 1
		useradd -m ci
		mkdir -p /tmp/gocache && chown -R ci /work /go/pkg/mod /tmp/gocache
		export GOMODCACHE=/go/pkg/mod GOCACHE=/tmp/gocache

		echo "##### scripts/verify.sh --go-only, non-root, with PostgreSQL"
		su ci -c "cd /work && PATH=/usr/local/go/bin:\$PATH ARTEX_PG_DSN=\"$DSN\" scripts/verify.sh --go-only --keep-going"
		ordinary=$?

		# Pattern copied from .github/workflows/ci.yml; compare it after each merge.
		echo "##### root tests"
		cd /work
		dir=$(mktemp -d) && chmod 755 "$dir"
		go test -race -c -o "$dir/server.test" ./server && (cd server && "$dir/server.test" -test.run \
			"Test(PermissionMigration|RunDir|ShareTask|ShareRun|ShareWith|TaskArchiveRestoreRunDirOwnership|PrepareExecPrivilege|IsolationSelf|LockDown)")
		root=$?

		echo "##### result: ordinary=$ordinary root=$root"
		[ "$ordinary" -eq 0 ] && [ "$root" -eq 0 ]
	'

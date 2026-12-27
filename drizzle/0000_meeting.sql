CREATE TABLE IF NOT EXISTS vault (owner TEXT NOT NULL, alias TEXT NOT NULL, base TEXT NOT NULL, box TEXT NOT NULL, PRIMARY KEY (owner, alias));
--> statement-breakpoint
CREATE TABLE IF NOT EXISTS consent (owner TEXT NOT NULL, sid TEXT NOT NULL, permit TEXT NOT NULL, scope TEXT NOT NULL, expires INTEGER NOT NULL, PRIMARY KEY(owner,sid));

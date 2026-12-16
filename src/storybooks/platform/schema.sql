PRAGMA foreign_keys = ON;

CREATE TABLE tables (
  id TEXT PRIMARY KEY NOT NULL,
  code TEXT NOT NULL UNIQUE COLLATE NOCASE,
  title TEXT NOT NULL,
  mode TEXT NOT NULL CHECK(mode IN ('open','preset')),
  status TEXT NOT NULL CHECK(status IN ('open','closed')),
  generation INTEGER NOT NULL DEFAULT 0 CHECK(generation >= 0),
  rev INTEGER NOT NULL DEFAULT 1 CHECK(rev > 0),
  created_at INTEGER NOT NULL
);

CREATE TABLE book_instances (
  id TEXT PRIMARY KEY NOT NULL,
  table_id TEXT NOT NULL REFERENCES tables(id),
  generation INTEGER NOT NULL CHECK(generation > 0),
  book_id TEXT NOT NULL, book_version TEXT NOT NULL, book_digest TEXT NOT NULL,
  ruleset_id TEXT NOT NULL, ruleset_version TEXT NOT NULL, ruleset_digest TEXT NOT NULL,
  contract_version INTEGER NOT NULL, manual_digest TEXT NOT NULL,
  phase TEXT NOT NULL CHECK(phase IN
    ('cover','synopsis','casting','reading','epilogue','bound','abandoned')),
  turn_state TEXT CHECK(turn_state IN
    ('plan','awaiting_kp','story','story_wait','awaiting_choice','result','rejected')),
  rev INTEGER NOT NULL DEFAULT 1 CHECK(rev > 0),
  world_version INTEGER NOT NULL DEFAULT 0 CHECK(world_version >= 0),
  epoch INTEGER NOT NULL DEFAULT 0 CHECK(epoch >= 0),
  active_intent_id TEXT, frontier INTEGER NOT NULL DEFAULT 0 CHECK(frontier >= 0),
  created_at INTEGER NOT NULL, started_at INTEGER, ended_at INTEGER,
  sign_until INTEGER, sealed_at INTEGER, ending_json TEXT,
  UNIQUE(table_id,generation),
  CHECK((phase='reading') = (turn_state IS NOT NULL)),
  CHECK(phase NOT IN ('reading','epilogue','bound') OR started_at IS NOT NULL),
  CHECK(phase NOT IN ('epilogue','bound') OR
        (ended_at IS NOT NULL AND ending_json IS NOT NULL AND sign_until IS NOT NULL)),
  CHECK((phase='bound') = (sealed_at IS NOT NULL))
);
CREATE UNIQUE INDEX one_unfinished ON book_instances(table_id)
  WHERE phase IN ('cover','synopsis','casting','reading','epilogue');

CREATE TABLE members (
  instance_id TEXT NOT NULL REFERENCES book_instances(id),
  id TEXT NOT NULL, principal_id TEXT NOT NULL, display_name TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('unassigned','player','keeper')),
  host INTEGER NOT NULL DEFAULT 0 CHECK(host IN (0,1)),
  agent_id TEXT, linked_to TEXT,
  status TEXT NOT NULL CHECK(status IN ('active','paused','left')),
  ready INTEGER NOT NULL DEFAULT 0 CHECK(ready IN (0,1)),
  rev INTEGER NOT NULL DEFAULT 1,
  joined_at INTEGER NOT NULL, signature_json TEXT, closed_at INTEGER,
  PRIMARY KEY(instance_id,id),
  FOREIGN KEY(instance_id,linked_to) REFERENCES members(instance_id,id),
  CHECK(agent_id IS NULL OR role='keeper'),
  CHECK(linked_to IS NULL OR (role='player' AND linked_to<>id))
);
CREATE UNIQUE INDEX one_keeper ON members(instance_id)
  WHERE role='keeper' AND status<>'left';
CREATE UNIQUE INDEX one_host ON members(instance_id)
  WHERE host=1 AND status<>'left';

CREATE TABLE characters (
  instance_id TEXT NOT NULL, id TEXT NOT NULL, seat_id TEXT NOT NULL,
  mode TEXT NOT NULL CHECK(mode IN ('pregen','custom')),
  template_id TEXT, archetype_id TEXT NOT NULL, exclusive_key TEXT,
  status TEXT NOT NULL CHECK(status IN ('draft','validated','locked')),
  rev INTEGER NOT NULL DEFAULT 1, descriptor_digest TEXT NOT NULL,
  draft_json TEXT NOT NULL, validation_digest TEXT, sheet_json TEXT,
  binding_json TEXT, locked_at INTEGER,
  PRIMARY KEY(instance_id,id), UNIQUE(instance_id,seat_id),
  FOREIGN KEY(instance_id,seat_id) REFERENCES members(instance_id,id),
  CHECK(mode<>'pregen' OR template_id IS NOT NULL),
  CHECK(status='draft' OR validation_digest IS NOT NULL),
  CHECK(status<>'locked' OR
        (sheet_json IS NOT NULL AND binding_json IS NOT NULL AND locked_at IS NOT NULL))
);
CREATE UNIQUE INDEX exclusive_cast ON characters(instance_id,exclusive_key)
  WHERE exclusive_key IS NOT NULL;

CREATE TABLE chapters (
  instance_id TEXT NOT NULL REFERENCES book_instances(id),
  ordinal INTEGER NOT NULL CHECK(ordinal > 0), title TEXT NOT NULL,
  first_seq INTEGER NOT NULL CHECK(first_seq > 0), last_seq INTEGER,
  opened_at INTEGER NOT NULL, closed_at INTEGER,
  PRIMARY KEY(instance_id,ordinal), UNIQUE(instance_id,first_seq),
  CHECK(last_seq IS NULL OR last_seq >= first_seq),
  CHECK((last_seq IS NULL) = (closed_at IS NULL))
);
CREATE UNIQUE INDEX open_chapter ON chapters(instance_id) WHERE closed_at IS NULL;

CREATE TABLE bound_editions (
  id TEXT PRIMARY KEY NOT NULL, instance_id TEXT NOT NULL REFERENCES book_instances(id),
  audience_key TEXT NOT NULL, reader_id TEXT,
  source_seq INTEGER NOT NULL CHECK(source_seq > 0),
  policy_digest TEXT NOT NULL, compiler_version INTEGER NOT NULL,
  manifest_ref TEXT NOT NULL, manifest_sha256 TEXT NOT NULL,
  created_at INTEGER NOT NULL,
  UNIQUE(instance_id,audience_key),
  FOREIGN KEY(instance_id,reader_id) REFERENCES members(instance_id,id),
  CHECK((audience_key='table' AND reader_id IS NULL) OR
        (reader_id IS NOT NULL AND audience_key='seat/' || reader_id))
);
CREATE TABLE edition_grants (
  edition_id TEXT NOT NULL REFERENCES bound_editions(id),
  principal_id TEXT NOT NULL, granted_at INTEGER NOT NULL, revoked_at INTEGER,
  PRIMARY KEY(edition_id,principal_id)
);
CREATE TRIGGER edition_no_update BEFORE UPDATE ON bound_editions
BEGIN SELECT RAISE(ABORT,'immutable edition'); END;
CREATE TRIGGER edition_no_delete BEFORE DELETE ON bound_editions
BEGIN SELECT RAISE(ABORT,'immutable edition'); END;
CREATE TRIGGER terminal_instance BEFORE UPDATE ON book_instances
WHEN OLD.phase IN ('bound','abandoned')
BEGIN SELECT RAISE(ABORT,'terminal instance'); END;

CREATE TABLE principals(id TEXT PRIMARY KEY, recovery TEXT UNIQUE, operator INTEGER DEFAULT 0, created INTEGER);
CREATE TABLE sessions(token TEXT PRIMARY KEY, principal TEXT REFERENCES principals, expires INTEGER);
CREATE TABLE presets(table_id TEXT PRIMARY KEY REFERENCES tables, allowed TEXT NOT NULL);
CREATE TABLE keeper_invites(instance_id TEXT REFERENCES book_instances,id TEXT UNIQUE, account TEXT,agent TEXT,
 status TEXT, PRIMARY KEY(instance_id,id));
CREATE UNIQUE INDEX pending_invite ON keeper_invites(instance_id) WHERE status='pending';
CREATE TABLE agent_tokens(token TEXT PRIMARY KEY, account TEXT,agent TEXT,scope TEXT,
 table_id TEXT REFERENCES tables,generation INTEGER,instance_id TEXT REFERENCES book_instances,expires INTEGER,revoked INTEGER DEFAULT 0);
CREATE TABLE agent_status(account TEXT,agent TEXT,updated INTEGER,state TEXT,PRIMARY KEY(account,agent));
CREATE TABLE media_grants(nonce TEXT PRIMARY KEY,principal TEXT REFERENCES principals,seat TEXT,
 instance_id TEXT,generation INTEGER,asset TEXT,policy INTEGER,cursor INTEGER,expires INTEGER,
 FOREIGN KEY(instance_id,seat) REFERENCES members);
CREATE TABLE intents(instance_id TEXT,id TEXT,seat TEXT,priority INTEGER,revision INTEGER DEFAULT 1,
 base INTEGER,status TEXT,payload TEXT,reason TEXT,PRIMARY KEY(instance_id,id),
 FOREIGN KEY(instance_id,seat) REFERENCES members);
CREATE UNIQUE INDEX open_intent ON intents(instance_id,seat) WHERE status IN ('active','queued','review','yielded','rejected');
CREATE UNIQUE INDEX active_intent ON intents(instance_id) WHERE status='active';
CREATE TABLE commands(instance_id TEXT,id TEXT,seat TEXT,kind TEXT,payload TEXT,status TEXT,
 created INTEGER,PRIMARY KEY(instance_id,id),FOREIGN KEY(instance_id,seat) REFERENCES members);
CREATE TABLE command_slots(instance_id TEXT,command_id TEXT,intent_id TEXT,epoch INTEGER,
 PRIMARY KEY(instance_id,command_id),FOREIGN KEY(instance_id,command_id) REFERENCES commands,
 FOREIGN KEY(instance_id,intent_id) REFERENCES intents);
CREATE TABLE mutations(instance_id TEXT REFERENCES book_instances,principal TEXT,seat TEXT,request_id TEXT,
 hash TEXT,result TEXT,PRIMARY KEY(instance_id,principal,seat,request_id));
CREATE TABLE beats(instance_id TEXT REFERENCES book_instances,id TEXT,position INTEGER,status TEXT,payload TEXT,
 PRIMARY KEY(instance_id,id),UNIQUE(instance_id,position));
CREATE TABLE events(instance_id TEXT REFERENCES book_instances,seq INTEGER,beat TEXT,actor TEXT,
 kind TEXT,payload TEXT,created INTEGER,PRIMARY KEY(instance_id,seq),
 FOREIGN KEY(instance_id,beat) REFERENCES beats);
CREATE TRIGGER events_immutable BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'immutable event'); END;
CREATE TRIGGER events_preserved BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'immutable event'); END;
CREATE TRIGGER released_immutable BEFORE UPDATE ON beats WHEN old.status='released' BEGIN SELECT RAISE(ABORT,'released'); END;
CREATE TABLE world_facts(instance_id TEXT REFERENCES book_instances,key TEXT,value TEXT,seq INTEGER,PRIMARY KEY(instance_id,key));
CREATE TABLE scene_memory(instance_id TEXT REFERENCES book_instances,scene TEXT,masks TEXT,PRIMARY KEY(instance_id,scene));
CREATE TABLE inventory(instance_id TEXT,seat TEXT,item_instance TEXT,item TEXT,count INTEGER,position TEXT,seq INTEGER,
 PRIMARY KEY(instance_id,seat,item_instance),FOREIGN KEY(instance_id,seat) REFERENCES members);
CREATE TABLE knowledge(instance_id TEXT,seat TEXT,fact TEXT,seq INTEGER,revoked INTEGER,
 PRIMARY KEY(instance_id,seat,fact),FOREIGN KEY(instance_id,seat) REFERENCES members);
CREATE TABLE unlocks(instance_id TEXT,seat TEXT,asset TEXT,seq INTEGER,revoked INTEGER,
 PRIMARY KEY(instance_id,seat,asset),FOREIGN KEY(instance_id,seat) REFERENCES members);
CREATE TABLE recognition(instance_id TEXT,seat TEXT,subject TEXT,seq INTEGER,reason TEXT,
 PRIMARY KEY(instance_id,seat,subject),FOREIGN KEY(instance_id,seat) REFERENCES members);
CREATE TABLE snapshots(instance_id TEXT,seat TEXT,beat TEXT,position INTEGER,data TEXT,journal_max INTEGER,
 PRIMARY KEY(instance_id,seat,beat),UNIQUE(instance_id,seat,position),
 FOREIGN KEY(instance_id,seat) REFERENCES members,FOREIGN KEY(instance_id,beat) REFERENCES beats);
CREATE TABLE receipts(instance_id TEXT,seat TEXT,cursor INTEGER,ack INTEGER DEFAULT 0,
 PRIMARY KEY(instance_id,seat),FOREIGN KEY(instance_id,seat) REFERENCES members);
CREATE TABLE rolls(instance_id TEXT,id TEXT,command_id TEXT,epoch INTEGER,inputs TEXT,card TEXT,used INTEGER DEFAULT 0,
 PRIMARY KEY(instance_id,id),FOREIGN KEY(instance_id,command_id) REFERENCES commands);
CREATE TRIGGER roll_frozen BEFORE UPDATE OF inputs,card,command_id,epoch ON rolls BEGIN SELECT RAISE(ABORT,'immutable roll'); END;
CREATE TABLE chargen_draws(instance_id TEXT,seat TEXT,pool TEXT,attempt INTEGER,id TEXT,faces TEXT,
 PRIMARY KEY(instance_id,seat,pool,attempt),FOREIGN KEY(instance_id,seat) REFERENCES members);
CREATE TABLE claims(instance_id TEXT,key TEXT,character TEXT,PRIMARY KEY(instance_id,key),
 FOREIGN KEY(instance_id,character) REFERENCES characters ON DELETE CASCADE);
CREATE TABLE seal_jobs(instance_id TEXT REFERENCES book_instances,audience_key TEXT,id TEXT UNIQUE,
 frozen TEXT,status TEXT,PRIMARY KEY(instance_id,audience_key));
CREATE TABLE artifacts(edition_id TEXT REFERENCES bound_editions,format TEXT,id TEXT UNIQUE,
 status TEXT,hash TEXT,size INTEGER,PRIMARY KEY(edition_id,format));
CREATE TABLE kp_notes(instance_id TEXT PRIMARY KEY REFERENCES book_instances,data TEXT,rev INTEGER);
CREATE TABLE book_bookmarks(edition_id TEXT REFERENCES bound_editions,principal TEXT REFERENCES principals,
 page INTEGER,PRIMARY KEY(edition_id,principal));
CREATE TABLE creations(principal TEXT REFERENCES principals,request_id TEXT,hash TEXT,result TEXT,PRIMARY KEY(principal,request_id));

CREATE INDEX event_beats ON events(instance_id,beat);
CREATE INDEX room_work ON commands(instance_id,status);
CREATE INDEX seat_access ON members(instance_id,principal_id);
CREATE INDEX agent_assignments ON members(principal_id,agent_id);
CREATE INDEX media_expiry ON media_grants(expires);
CREATE INDEX shelf_access ON edition_grants(principal_id,revoked_at);
CREATE INDEX due ON book_instances(phase,sign_until);
CREATE TRIGGER no_released_delete BEFORE DELETE ON beats WHEN old.status='released'
BEGIN SELECT RAISE(ABORT,'released'); END;
CREATE TRIGGER no_roll_delete BEFORE DELETE ON rolls
BEGIN SELECT RAISE(ABORT,'immutable roll'); END;
CREATE TRIGGER no_snapshot_update BEFORE UPDATE ON snapshots
BEGIN SELECT RAISE(ABORT,'immutable snapshot'); END;
CREATE TRIGGER no_snapshot_delete BEFORE DELETE ON snapshots
BEGIN SELECT RAISE(ABORT,'immutable snapshot'); END;

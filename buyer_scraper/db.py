import uuid
from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def utcnow():
    return datetime.now(timezone.utc)


class ScrapeRun(db.Model):
    __tablename__ = "scrape_runs"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    started_at = db.Column(db.DateTime, default=utcnow)
    finished_at = db.Column(db.DateTime, nullable=True)
    keyword = db.Column(db.String(255), nullable=False)
    country = db.Column(db.String(10), nullable=False)
    hs_code = db.Column(db.String(20), nullable=True)
    record_count = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default="running")  # running | done | failed

    def to_dict(self):
        return {
            "id": self.id,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "keyword": self.keyword,
            "country": self.country,
            "hs_code": self.hs_code,
            "record_count": self.record_count,
            "status": self.status,
        }


class StagingRecord(db.Model):
    __tablename__ = "staging_records"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    job_id = db.Column(db.String(36), nullable=False, index=True)
    source = db.Column(db.String(100), nullable=False)
    scraped_at = db.Column(db.DateTime, default=utcnow)
    company = db.Column(db.String(500))
    location = db.Column(db.String(500))
    email = db.Column(db.String(255))
    website_url = db.Column(db.String(1000))
    raw_html_snippet = db.Column(db.Text)
    status = db.Column(db.String(20), default="pending")  # pending | passed | failed


class Result(db.Model):
    __tablename__ = "results"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    run_id = db.Column(db.String(36), nullable=False, index=True)
    source = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=utcnow)
    company = db.Column(db.String(500))
    country = db.Column(db.String(255))
    email = db.Column(db.String(255))
    website_url = db.Column(db.String(1000))
    buyer_type = db.Column(db.String(100), nullable=True)
    company_size = db.Column(db.String(50), nullable=True)
    email_valid = db.Column(db.Boolean, default=False)
    url_valid = db.Column(db.Boolean, default=False)

    def to_dict(self):
        return {
            "id": self.id,
            "run_id": self.run_id,
            "source": self.source,
            "company": self.company,
            "country": self.country,
            "email": self.email,
            "website_url": self.website_url,
            "buyer_type": self.buyer_type,
            "company_size": self.company_size,
            "email_valid": self.email_valid,
            "url_valid": self.url_valid,
        }


def init_db(app):
    db.init_app(app)
    with app.app_context():
        db.create_all()

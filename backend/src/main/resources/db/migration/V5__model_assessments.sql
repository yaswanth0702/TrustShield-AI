-- Preserve previous scan results and expand the owner-ready schema only.
ALTER TABLE app_v1.scans DROP CONSTRAINT scans_kind_check;
ALTER TABLE app_v1.scans ADD CONSTRAINT scans_kind_check CHECK (kind IN ('TEXT','URL','URL_ML','SMS','EMAIL','JOB','RENTAL','DOCUMENT','AUDIO','VIDEO'));
ALTER TABLE app_v1.assessments DROP CONSTRAINT assessments_score_kind_check;
ALTER TABLE app_v1.assessments ADD CONSTRAINT assessments_score_kind_check CHECK (score_kind IN ('HEURISTIC','SPAM_MODEL_UNCALIBRATED','PHISHING_MODEL_UNCALIBRATED','NONE'));
ALTER TABLE app_v1.assessments DROP CONSTRAINT assessment_preview_metadata_check;
ALTER TABLE app_v1.assessments ADD CONSTRAINT assessment_preview_metadata_check
 CHECK ((level IS NULL AND method IS NULL) OR
 (level IS NOT NULL AND method IS NOT NULL AND length(trim(method))>0
 AND level IN ('HIGH','REVIEW','LIMITED_SIGNALS','SPAM_SIGNALS','LIMITED_SPAM_SIGNALS','PHISHING_SIGNALS','LIMITED_PHISHING_SIGNALS','INCONCLUSIVE')));

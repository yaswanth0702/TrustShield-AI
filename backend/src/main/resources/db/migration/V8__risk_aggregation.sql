-- Preserve legacy assessments; allow qualitative combined assessments without a scalar score.
ALTER TABLE app_v1.scans DROP CONSTRAINT scans_kind_check;
ALTER TABLE app_v1.scans ADD CONSTRAINT scans_kind_check CHECK
 (kind IN ('TEXT','URL','URL_ML','SMS','EMAIL','JOB','RENTAL','DOCUMENT','AUDIO','VIDEO','SMS_RISK','URL_RISK'));
ALTER TABLE app_v1.assessments ADD COLUMN risk_report JSONB;
DO $$
DECLARE old_check text;
BEGIN
 SELECT conname INTO STRICT old_check FROM pg_constraint
 WHERE conrelid='app_v1.assessments'::regclass AND contype='c'
   AND pg_get_constraintdef(oid) LIKE '%status%' AND pg_get_constraintdef(oid) LIKE '%score_kind%';
 EXECUTE format('ALTER TABLE app_v1.assessments DROP CONSTRAINT %I',old_check);
END $$;
ALTER TABLE app_v1.assessments ADD CONSTRAINT assessment_score_semantics_check CHECK (
 (risk_report IS NULL AND policy_version<>'risk-aggregation-v1' AND (
   (status IN ('INCONCLUSIVE','UNAVAILABLE') AND score IS NULL AND score_kind='NONE') OR
   (status='AVAILABLE' AND score IS NOT NULL AND score_kind<>'NONE') OR
   (status='PARTIAL' AND ((score IS NULL AND score_kind='NONE') OR (score IS NOT NULL AND score_kind<>'NONE')))
 )) OR
 (risk_report IS NOT NULL AND jsonb_typeof(risk_report)='object'
  AND policy_version='risk-aggregation-v1' AND method IS NOT NULL AND method=policy_version
  AND score IS NULL AND score_kind='NONE' AND status IN ('AVAILABLE','PARTIAL','INCONCLUSIVE')
  AND level IS NOT NULL AND level IN ('HIGH','REVIEW','LIMITED_SIGNALS','INCONCLUSIVE')
  AND COALESCE(risk_report->>'policyVersion'=policy_version,false)
  AND COALESCE(risk_report->>'status'=status,false)
  AND COALESCE(risk_report->>'level'=level,false)
  AND COALESCE(jsonb_typeof(risk_report->'components')='array',false))
);

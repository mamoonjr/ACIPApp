-- Dev bootstrap: AI risk + community statistics tables (ORM-aligned).
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

IF OBJECT_ID('dbo.RiskIndicators', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.RiskIndicators (
        RiskIndicatorId     BIGINT          NOT NULL IDENTITY(1, 1) PRIMARY KEY,
        TenantId            INT             NOT NULL,
        SourceType          NVARCHAR(20)    NOT NULL,
        SourceId            BIGINT          NOT NULL,
        IndicatorType       NVARCHAR(50)    NOT NULL,
        RiskScore           DECIMAL(9, 6)   NOT NULL,
        Severity            NVARCHAR(20)    NOT NULL,
        ConfidenceScore     DECIMAL(5, 4)   NOT NULL,
        Explanation         NVARCHAR(2000)  NOT NULL,
        SupportingEvidence  NVARCHAR(MAX)   NULL,
        InferenceDisclaimer NVARCHAR(200)   NOT NULL
            CONSTRAINT DF_RiskIndicators_Disclaimer DEFAULT (N'Analytical inference — not confirmed fact'),
        ModelVersion        NVARCHAR(50)    NULL,
        CreatedAtUtc        DATETIME2(3)    NOT NULL CONSTRAINT DF_RiskIndicators_Created DEFAULT (SYSUTCDATETIME()),
        CONSTRAINT FK_RiskIndicators_Tenants FOREIGN KEY (TenantId) REFERENCES dbo.Tenants (TenantId)
    );
    CREATE INDEX IX_RiskIndicators_Tenant_Source ON dbo.RiskIndicators (TenantId, SourceType, SourceId);
    CREATE INDEX IX_RiskIndicators_Tenant_Severity ON dbo.RiskIndicators (TenantId, Severity);
    CREATE INDEX IX_RiskIndicators_RiskScore ON dbo.RiskIndicators (RiskScore DESC);
END
GO

IF OBJECT_ID('dbo.CommunityStatistics', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.CommunityStatistics (
        StatisticId         BIGINT          NOT NULL IDENTITY(1, 1) PRIMARY KEY,
        TenantId            INT             NOT NULL,
        CommunityId         NVARCHAR(100)   NOT NULL,
        MemberCount         INT             NOT NULL CONSTRAINT DF_CommunityStats_Members DEFAULT (0),
        InternalEdgeCount   INT             NOT NULL CONSTRAINT DF_CommunityStats_Edges DEFAULT (0),
        Density             DECIMAL(10, 6)  NULL,
        Algorithm           NVARCHAR(50)    NULL,
        CalculatedAtUtc     DATETIME2(3)    NOT NULL CONSTRAINT DF_CommunityStats_Calc DEFAULT (SYSUTCDATETIME()),
        CONSTRAINT FK_CommunityStatistics_Tenants FOREIGN KEY (TenantId) REFERENCES dbo.Tenants (TenantId)
    );
    CREATE INDEX IX_CommunityStatistics_Tenant_Community ON dbo.CommunityStatistics (TenantId, CommunityId);
END
GO

IF OBJECT_ID('dbo.RiskStatistics', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.RiskStatistics (
        StatisticId                 BIGINT          NOT NULL IDENTITY(1, 1) PRIMARY KEY,
        TenantId                    INT             NOT NULL,
        PhoneId                     BIGINT          NULL,
        RelationshipId              BIGINT          NULL,
        RiskScore                   DECIMAL(9, 6)   NOT NULL CONSTRAINT DF_RiskStats_Score DEFAULT (0),
        AnomalyCount                INT             NOT NULL CONSTRAINT DF_RiskStats_Anomaly DEFAULT (0),
        HighRiskIndicatorCount      INT             NOT NULL CONSTRAINT DF_RiskStats_HighRisk DEFAULT (0),
        PeriodStart                 DATE            NULL,
        PeriodEnd                   DATE            NULL,
        CalculatedAtUtc             DATETIME2(3)    NOT NULL CONSTRAINT DF_RiskStats_Calc DEFAULT (SYSUTCDATETIME()),
        CONSTRAINT FK_RiskStatistics_Tenants FOREIGN KEY (TenantId) REFERENCES dbo.Tenants (TenantId)
    );
    CREATE INDEX IX_RiskStatistics_Tenant_Phone ON dbo.RiskStatistics (TenantId, PhoneId);
    CREATE INDEX IX_RiskStatistics_RiskScore ON dbo.RiskStatistics (RiskScore DESC);
END
GO

-- Align Phones + ImportJobs columns with SQLAlchemy ORM for ETL and demo seeding.
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

IF COL_LENGTH('dbo.Phones', 'OriginalNumber') IS NULL
BEGIN
    ALTER TABLE dbo.Phones ADD
        OriginalNumber NVARCHAR(50) NULL,
        NormalizedNumber NVARCHAR(20) NULL,
        InternationalFormat NVARCHAR(20) NULL;
END
GO

IF COL_LENGTH('dbo.Phones', 'OriginalNumber') IS NOT NULL
   AND EXISTS (SELECT 1 FROM dbo.Phones WHERE OriginalNumber IS NULL AND E164 IS NOT NULL)
BEGIN
    UPDATE dbo.Phones
    SET OriginalNumber = E164,
        InternationalFormat = E164,
        NormalizedNumber = REPLACE(E164, '+', '')
    WHERE E164 IS NOT NULL AND OriginalNumber IS NULL;
END
GO

IF COL_LENGTH('dbo.Phones', 'OriginalNumber') IS NOT NULL
BEGIN
    ALTER TABLE dbo.Phones ALTER COLUMN OriginalNumber NVARCHAR(50) NOT NULL;
    ALTER TABLE dbo.Phones ALTER COLUMN NormalizedNumber NVARCHAR(20) NOT NULL;
    ALTER TABLE dbo.Phones ALTER COLUMN InternationalFormat NVARCHAR(20) NOT NULL;
END
GO

IF COL_LENGTH('dbo.Phones', 'InternationalFormat') IS NOT NULL
   AND NOT EXISTS (
        SELECT 1 FROM sys.indexes
        WHERE name = 'IX_Phones_InternationalFormat' AND object_id = OBJECT_ID('dbo.Phones')
    )
    CREATE INDEX IX_Phones_InternationalFormat ON dbo.Phones (InternationalFormat);
GO

IF COL_LENGTH('dbo.Phones', 'Operator') IS NULL
    ALTER TABLE dbo.Phones ADD Operator NVARCHAR(100) NULL;
GO

IF COL_LENGTH('dbo.Phones', 'E164') IS NOT NULL
BEGIN
    ALTER TABLE dbo.Phones ALTER COLUMN E164 NVARCHAR(20) NULL;
END
GO

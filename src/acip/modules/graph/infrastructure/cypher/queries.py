"""Cypher queries for ACIP graph operations."""

SCHEMA_STATEMENTS = [
    "CREATE CONSTRAINT phone_unique IF NOT EXISTS FOR (p:Phone) REQUIRE (p.tenantId, p.phoneId) IS UNIQUE",
    "CREATE CONSTRAINT conversation_unique IF NOT EXISTS FOR (c:Conversation) REQUIRE (c.tenantId, c.conversationId) IS UNIQUE",
    "CREATE CONSTRAINT topic_unique IF NOT EXISTS FOR (t:Topic) REQUIRE (t.tenantId, t.topicId) IS UNIQUE",
    "CREATE CONSTRAINT entity_unique IF NOT EXISTS FOR (e:Entity) REQUIRE (e.tenantId, e.entityId) IS UNIQUE",
    "CREATE INDEX phone_tenant_idx IF NOT EXISTS FOR (p:Phone) ON (p.tenantId)",
]

UPSERT_PHONES = """
UNWIND $rows AS row
WITH row WHERE row.tenantId = $tenantId
MERGE (p:Phone {tenantId: row.tenantId, phoneId: row.phoneId})
SET p.internationalFormat = row.internationalFormat,
    p.label = row.label,
    p.countryCode = row.countryCode,
    p.isActive = coalesce(row.isActive, true),
    p.syncedAt = datetime()
RETURN count(p) AS cnt
"""

UPSERT_CONVERSATIONS = """
UNWIND $rows AS row
WITH row WHERE row.tenantId = $tenantId
MERGE (c:Conversation {tenantId: row.tenantId, conversationId: row.conversationId})
SET c.messageCount = row.messageCount,
    c.firstMessageAt = CASE WHEN row.firstMessageAt IS NULL THEN c.firstMessageAt ELSE datetime(row.firstMessageAt) END,
    c.lastMessageAt = CASE WHEN row.lastMessageAt IS NULL THEN c.lastMessageAt ELSE datetime(row.lastMessageAt) END,
    c.participantCount = row.participantCount,
    c.syncedAt = datetime()
WITH c, row
UNWIND row.participants AS participant
MERGE (p:Phone {tenantId: row.tenantId, phoneId: participant.phoneId})
MERGE (p)-[:PARTICIPATES_IN]->(c)
RETURN count(DISTINCT c) AS cnt
"""

UPSERT_CONNECTED = """
UNWIND $rows AS row
WITH row WHERE row.tenantId = $tenantId AND row.phoneAId <> row.phoneBId
MERGE (a:Phone {tenantId: row.tenantId, phoneId: row.phoneAId})
MERGE (b:Phone {tenantId: row.tenantId, phoneId: row.phoneBId})
WITH row, a, b,
     CASE WHEN a.phoneId < b.phoneId THEN a ELSE b END AS n1,
     CASE WHEN a.phoneId < b.phoneId THEN b ELSE a END AS n2
MERGE (n1)-[u:CONNECTED_TO]-(n2)
SET u.callCount = row.totalCalls,
    u.smsCount = row.totalSms,
    u.totalDurationSeconds = row.totalCallDurationSeconds,
    u.totalWeight = toFloat(row.totalCalls) + toFloat(row.totalSms)
                  + (toFloat(row.totalCallDurationSeconds) / 3600.0),
    u.firstContactAt = CASE WHEN row.firstContactAt IS NULL THEN u.firstContactAt ELSE datetime(row.firstContactAt) END,
    u.lastContactAt = CASE WHEN row.lastContactAt IS NULL THEN u.lastContactAt ELSE datetime(row.lastContactAt) END,
    u.sqlRelationshipScore = row.relationshipStrengthScore,
    u.syncedAt = datetime()
RETURN count(u) AS cnt
"""

UPSERT_INTELLIGENCE = """
UNWIND $topicRows AS row
WITH row WHERE row.tenantId = $tenantId
MERGE (t:Topic {tenantId: row.tenantId, topicId: row.topicId})
SET t.slug = row.slug, t.name = row.name, t.isSystemTopic = coalesce(row.isSystemTopic, false)
WITH count(*) AS topicsDone
UNWIND $mentionRows AS row
WITH topicsDone, row WHERE row.tenantId = $tenantId
MERGE (c:Conversation {tenantId: row.tenantId, conversationId: row.conversationId})
MERGE (e:Entity {tenantId: row.tenantId, entityId: row.entityId})
SET e.typeCode = row.typeCode, e.canonicalValue = row.canonicalValue, e.normalizedValue = row.normalizedValue
MERGE (c)-[m:MENTIONS]->(e)
SET m.mentionText = row.mentionText,
    m.confidenceScore = row.confidenceScore,
    m.explanation = row.explanation,
    m.inferenceDisclaimer = 'Analytical inference — not confirmed fact'
WITH topicsDone, count(m) AS mentionCnt
MATCH (c2:Conversation {tenantId: $tenantId})-[b:BELONGS_TO_TOPIC]->(:Topic)
WHERE false
WITH topicsDone, mentionCnt
RETURN topicsDone + mentionCnt AS cnt
"""

UPSERT_TOPIC_LINKS = """
UNWIND $topicLinkRows AS row
WITH row WHERE row.tenantId = $tenantId
MERGE (c:Conversation {tenantId: row.tenantId, conversationId: row.conversationId})
MERGE (t:Topic {tenantId: row.tenantId, topicId: row.topicId})
SET t.slug = row.slug, t.name = row.name
MERGE (c)-[b:BELONGS_TO_TOPIC]->(t)
SET b.confidenceScore = row.confidenceScore,
    b.explanation = row.explanation,
    b.inferenceDisclaimer = 'Analytical inference — not confirmed fact'
RETURN count(b) AS cnt
"""

DEGREE_CENTRALITY = """
MATCH (p:Phone {tenantId: $tenantId})
OPTIONAL MATCH (p)-[c:CONNECTED_TO]-()
WITH p, count(c) AS undirectedDegree
SET p.degree = undirectedDegree, p.degreeComputedAt = datetime()
WITH p
OPTIONAL MATCH (p)<-[:CALLS|SMS]-()
SET p.inDegree = count(*)
WITH p
OPTIONAL MATCH (p)-[:CALLS|SMS]->()
SET p.outDegree = count(*)
"""

INFLUENCERS = """
MATCH (p:Phone {tenantId: $tenantId})
WITH p, coalesce(p.pagerank, 0.0) AS pr, coalesce(toFloat(p.outDegree), 0.0) AS outDeg, coalesce(p.betweenness, 0.0) AS bt
WITH collect({p: p, pr: pr, outDeg: outDeg, bt: bt}) AS rows
WITH rows,
     reduce(m = 0.0, x IN rows | CASE WHEN x.pr > m THEN x.pr ELSE m END) AS maxPr,
     reduce(m = 0.0, x IN rows | CASE WHEN x.outDeg > m THEN x.outDeg ELSE m END) AS maxOut,
     reduce(m = 0.0, x IN rows | CASE WHEN x.bt > m THEN x.bt ELSE m END) AS maxBt
UNWIND rows AS row
WITH row.p AS p, row.pr AS pr, row.outDeg AS outDeg, row.bt AS bt, maxPr, maxOut, maxBt
WITH p,
     CASE WHEN maxPr > 0 THEN pr / maxPr ELSE 0.0 END AS nPr,
     CASE WHEN maxOut > 0 THEN outDeg / maxOut ELSE 0.0 END AS nOut,
     CASE WHEN maxBt > 0 THEN bt / maxBt ELSE 0.0 END AS nBt
SET p.influenceScore = 0.50 * nPr + 0.30 * nOut + 0.20 * nBt,
    p.influenceComputedAt = datetime()
"""

RELATIONSHIP_RANKING = """
MATCH (a:Phone {tenantId: $tenantId})-[u:CONNECTED_TO]-(b:Phone {tenantId: $tenantId})
WHERE $phoneId IS NULL OR a.phoneId = $phoneId OR b.phoneId = $phoneId
WITH u, a, b,
     coalesce(u.callCount, 0) AS calls, coalesce(u.smsCount, 0) AS sms,
     coalesce(toFloat(u.totalDurationSeconds) / 3600.0, 0.0) AS durH, u.lastContactAt AS lastAt
OPTIONAL MATCH (a)-[ab:CALLS|SMS]->(b)
OPTIONAL MATCH (b)-[ba:CALLS|SMS]->(a)
WITH u, a, b, calls, sms, durH, lastAt, CASE WHEN ab IS NOT NULL AND ba IS NOT NULL THEN 1.0 ELSE 0.0 END AS mutual
WITH collect({u: u, a: a, b: b, calls: calls, sms: sms, durH: durH, lastAt: lastAt, mutual: mutual}) AS edges
WITH edges,
     reduce(m = 0, e IN edges | CASE WHEN e.calls > m THEN e.calls ELSE m END) AS maxCalls,
     reduce(m = 0, e IN edges | CASE WHEN e.sms > m THEN e.sms ELSE m END) AS maxSms,
     reduce(m = 0.0, e IN edges | CASE WHEN e.durH > m THEN e.durH ELSE m END) AS maxDur
UNWIND edges AS e
WITH e, maxCalls, maxSms, maxDur,
     CASE WHEN maxCalls > 0 THEN toFloat(e.calls) / maxCalls ELSE 0.0 END AS nCalls,
     CASE WHEN maxSms > 0 THEN toFloat(e.sms) / maxSms ELSE 0.0 END AS nSms,
     CASE WHEN maxDur > 0 THEN e.durH / maxDur ELSE 0.0 END AS nDur, e.mutual AS mutual
SET e.u.relationshipRank = 0.35 * nCalls + 0.25 * nSms + 0.20 * nDur + 0.10 * mutual + 0.10 * 0.5,
    e.u.rankComputedAt = datetime()
"""

EGO_NETWORK = """
MATCH (center:Phone {tenantId: $tenantId, phoneId: $phoneId})
OPTIONAL MATCH (center)-[u:CONNECTED_TO]-(neighbor:Phone)
WITH center, neighbor, u
ORDER BY u.relationshipRank DESC
LIMIT $limit
RETURN center.phoneId AS phoneId,
       center.internationalFormat AS internationalFormat,
       center.label AS label,
       center.degree AS degree,
       center.pagerank AS pagerank,
       center.influenceScore AS influenceScore,
       center.communityId AS communityId,
       collect({
         phoneId: neighbor.phoneId,
         internationalFormat: neighbor.internationalFormat,
         label: neighbor.label,
         relationshipRank: u.relationshipRank,
         totalWeight: u.totalWeight
       }) AS neighbors
"""

SHORTEST_PATH = """
MATCH (source:Phone {tenantId: $tenantId, phoneId: $sourcePhoneId}),
      (target:Phone {tenantId: $tenantId, phoneId: $targetPhoneId})
MATCH path = shortestPath((source)-[:CONNECTED_TO*..6]-(target))
RETURN [n IN nodes(path) | {
  phoneId: n.phoneId,
  internationalFormat: n.internationalFormat,
  label: n.label
}] AS pathNodes,
length(path) AS hopCount,
reduce(w = 0.0, r IN relationships(path) | w + coalesce(r.totalWeight, 1.0)) AS pathWeight
LIMIT 1
"""

TOP_INFLUENCERS = """
MATCH (p:Phone {tenantId: $tenantId})
WHERE p.influenceScore IS NOT NULL
RETURN p.phoneId AS phoneId, p.internationalFormat AS internationalFormat,
       p.influenceScore AS influenceScore, p.pagerank AS pagerank,
       p.degree AS degree, p.betweenness AS betweenness, p.communityId AS communityId
ORDER BY p.influenceScore DESC
LIMIT $limit
"""

RANKED_RELATIONSHIPS = """
MATCH (a:Phone {tenantId: $tenantId})-[u:CONNECTED_TO]-(b:Phone)
WHERE ($phoneId IS NULL AND a.phoneId < b.phoneId) OR a.phoneId = $phoneId OR b.phoneId = $phoneId
RETURN a.phoneId AS phoneA, b.phoneId AS phoneB,
       a.internationalFormat AS numberA, b.internationalFormat AS numberB,
       coalesce(u.callCount, 0) AS callCount, coalesce(u.smsCount, 0) AS smsCount,
       u.relationshipRank AS relationshipRank, u.lastContactAt AS lastContactAt
ORDER BY u.relationshipRank DESC
LIMIT $limit
"""

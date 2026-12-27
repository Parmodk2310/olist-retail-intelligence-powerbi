-- Purpose: Clean Brazilian state centroid lookup for Power BI Brazil bubble map (D-18).
-- Grain: 1 row per Brazilian customer state (27 rows: AC..TO).
-- Guardrail: Averages ONLY dwh.dim_geography coordinates strictly inside Brazil's mainland
-- bounding box (lat -33.8 to 5.3, lon -74.0 to -34.8) so outlier islands do not skew zoom.

CREATE OR REPLACE VIEW dwh.v_state_map AS
WITH customer_states AS (
    SELECT DISTINCT customer_state AS state_code
    FROM dwh.dim_customer
    WHERE customer_state IS NOT NULL
),
state_names(state_code, state_name) AS (
    VALUES
        ('AC', 'Acre'),
        ('AL', 'Alagoas'),
        ('AM', 'Amazonas'),
        ('AP', 'Amapa'),
        ('BA', 'Bahia'),
        ('CE', 'Ceara'),
        ('DF', 'Distrito Federal'),
        ('ES', 'Espirito Santo'),
        ('GO', 'Goias'),
        ('MA', 'Maranhao'),
        ('MG', 'Minas Gerais'),
        ('MS', 'Mato Grosso do Sul'),
        ('MT', 'Mato Grosso'),
        ('PA', 'Para'),
        ('PB', 'Paraiba'),
        ('PE', 'Pernambuco'),
        ('PI', 'Piaui'),
        ('PR', 'Parana'),
        ('RJ', 'Rio de Janeiro'),
        ('RN', 'Rio Grande do Norte'),
        ('RO', 'Rondonia'),
        ('RR', 'Roraima'),
        ('RS', 'Rio Grande do Sul'),
        ('SC', 'Santa Catarina'),
        ('SE', 'Sergipe'),
        ('SP', 'Sao Paulo'),
        ('TO', 'Tocantins')
),
bounded_geo AS (
    SELECT
        state AS state_code,
        AVG(latitude)::double precision AS centroid_lat,
        AVG(longitude)::double precision AS centroid_lon
    FROM dwh.dim_geography
    WHERE latitude BETWEEN -33.8 AND 5.3
      AND longitude BETWEEN -74.0 AND -34.8
    GROUP BY state
)
SELECT
    cs.state_code,
    sn.state_name,
    ROUND(bg.centroid_lat::numeric, 6)::double precision AS centroid_lat,
    ROUND(bg.centroid_lon::numeric, 6)::double precision AS centroid_lon
FROM customer_states AS cs
INNER JOIN state_names AS sn
    ON sn.state_code = cs.state_code
INNER JOIN bounded_geo AS bg
    ON bg.state_code = cs.state_code
ORDER BY cs.state_code;

-- Reproducible, idempotent seed data for GramaKart Tamil Nadu launch
-- Follows Section 4 of Phase 2B specification:
--   - Tamil Nadu state (GST code '33') + major districts + towns/localities + valid 6-digit pincodes
--   - Central warehouse demonstration records: TN-CHN-01, TN-CBE-01, TN-MDU-01 (+ base zones & serviceability)
--   - Baseline product categories for Tamil Nadu marketplace
--   - NO fake customers, NO fake sellers, NO fake orders, NO fake transactions

BEGIN;

-- 1. State: Tamil Nadu (launch active) + neighboring states inactive for pan-India readiness
INSERT INTO public.states (code, name, gst_state_code, is_launch_active)
VALUES
    ('TN', 'Tamil Nadu', '33', TRUE),
    ('KA', 'Karnataka', '29', FALSE),
    ('KL', 'Kerala', '32', FALSE),
    ('AP', 'Andhra Pradesh', '37', FALSE)
ON CONFLICT (code) DO UPDATE
SET name = EXCLUDED.name,
    gst_state_code = EXCLUDED.gst_state_code,
    is_launch_active = EXCLUDED.is_launch_active;

-- 2. Major Tamil Nadu Districts
WITH tn AS (
    SELECT id FROM public.states WHERE code = 'TN'
)
INSERT INTO public.districts (state_id, name, code, is_active)
SELECT tn.id, d.name, d.code, TRUE
FROM tn
CROSS JOIN (
    VALUES
        ('Chennai', 'TN-CHE'),
        ('Coimbatore', 'TN-CBE'),
        ('Madurai', 'TN-MDU'),
        ('Erode', 'TN-ERD'),
        ('Tiruchirappalli', 'TN-TRY'),
        ('Salem', 'TN-SLM'),
        ('Tirunelveli', 'TN-TVL'),
        ('Thanjavur', 'TN-TNJ'),
        ('Kancheepuram', 'TN-KPM'),
        ('Karur', 'TN-KAR'),
        ('Tiruppur', 'TN-TPR'),
        ('Dindigul', 'TN-DGL'),
        ('Vellore', 'TN-VLR'),
        ('Thoothukudi', 'TN-TTK'),
        ('Kanyakumari', 'TN-KKM')
) AS d(name, code)
ON CONFLICT (state_id, name) DO UPDATE
SET code = EXCLUDED.code,
    is_active = TRUE;

-- 3. Representative Cities, Towns & Serviceable PIN Codes across Tamil Nadu
WITH tn_districts AS (
    SELECT d.id, d.name
    FROM public.districts d
    JOIN public.states s ON s.id = d.state_id
    WHERE s.code = 'TN'
)
INSERT INTO public.pincodes (code, district_id, locality_name, is_serviceable)
SELECT p.code, td.id, p.locality_name, p.is_serviceable
FROM (
    VALUES
        ('600001', 'Chennai', 'Parrys / George Town, Chennai', TRUE),
        ('600032', 'Chennai', 'Guindy Industrial Estate, Chennai', TRUE),
        ('600058', 'Chennai', 'Ambattur Industrial Estate, Chennai', TRUE),
        ('641001', 'Coimbatore', 'Town Hall, Coimbatore', TRUE),
        ('641014', 'Coimbatore', 'Peelamedu, Coimbatore', TRUE),
        ('641021', 'Coimbatore', 'SIDCO Industrial Estate, Coimbatore', TRUE),
        ('625001', 'Madurai', 'Madurai City Center', TRUE),
        ('625007', 'Madurai', 'K. Pudur, Madurai', TRUE),
        ('625020', 'Madurai', 'Anna Nagar, Madurai', TRUE),
        ('638001', 'Erode', 'Erode Fort / Market', TRUE),
        ('638004', 'Erode', 'Perundurai Road, Erode', TRUE),
        ('620001', 'Tiruchirappalli', 'Cantonment, Tiruchirappalli', TRUE),
        ('636001', 'Salem', 'Salem Town', TRUE),
        ('627001', 'Tirunelveli', 'Palayamkottai, Tirunelveli', TRUE),
        ('613001', 'Thanjavur', 'Thanjavur Town', TRUE),
        ('631501', 'Kancheepuram', 'Kancheepuram Silk Cluster', TRUE),
        ('639001', 'Karur', 'Karur Handloom Hub', TRUE),
        ('641601', 'Tiruppur', 'Tiruppur Cotton Town', TRUE),
        ('624001', 'Dindigul', 'Dindigul Town', TRUE),
        ('632001', 'Vellore', 'Vellore Fort', TRUE),
        ('628001', 'Thoothukudi', 'Thoothukudi Port Town', TRUE),
        ('629001', 'Kanyakumari', 'Nagercoil, Kanyakumari', TRUE)
) AS p(code, district_name, locality_name, is_serviceable)
JOIN tn_districts td ON td.name = p.district_name
ON CONFLICT (code) DO UPDATE
SET district_id = EXCLUDED.district_id,
    locality_name = EXCLUDED.locality_name,
    is_serviceable = EXCLUDED.is_serviceable;

-- 4. Demonstration GramaKart Central Warehouses (TN-CHN-01, TN-CBE-01, TN-MDU-01)
INSERT INTO public.warehouses (code, name, address_line1, city, pincode_id, contact_phone, is_active)
SELECT w.code, w.name, w.address_line1, w.city, p.id, w.contact_phone, TRUE
FROM (
    VALUES
        ('TN-CHN-01', 'GramaKart Chennai Central Hub (Demo)', 'Plot 14, SIDCO Industrial Estate, Ambattur', 'Chennai', '600058', '+914400000101'),
        ('TN-CBE-01', 'GramaKart Coimbatore Western Hub (Demo)', 'Phase II, SIDCO Kurichi, Pollachi Main Rd', 'Coimbatore', '641021', '+914220000102'),
        ('TN-MDU-01', 'GramaKart Madurai Southern Hub (Demo)', 'Kappalur Agro Logistics Park, NH-44', 'Madurai', '625007', '+914520000103')
) AS w(code, name, address_line1, city, pincode_code, contact_phone)
JOIN public.pincodes p ON p.code = w.pincode_code
ON CONFLICT (code) DO UPDATE
SET name = EXCLUDED.name,
    address_line1 = EXCLUDED.address_line1,
    city = EXCLUDED.city,
    pincode_id = EXCLUDED.pincode_id,
    is_active = TRUE;

-- 5. Default Warehouse Zones for each Demonstration Hub
INSERT INTO public.warehouse_zones (warehouse_id, code, name, zone_type, is_active)
SELECT wh.id, z.code, z.name, z.zone_type, TRUE
FROM public.warehouses wh
CROSS JOIN (
    VALUES
        ('RCV-01', 'Inbound Receiving Dock', 'receiving'),
        ('STR-01', 'Ambient Rack Storage', 'storage'),
        ('QRN-01', 'QC Quarantine Area', 'quarantine'),
        ('PCK-01', 'Order Packing Bay', 'packing'),
        ('DSP-01', 'Carrier Dispatch Staging', 'dispatch')
) AS z(code, name, zone_type)
WHERE wh.code IN ('TN-CHN-01', 'TN-CBE-01', 'TN-MDU-01')
ON CONFLICT (warehouse_id, code) DO NOTHING;

-- 6. Default Warehouse Serviceability across Seeded Tamil Nadu Districts
WITH tn_districts AS (
    SELECT d.id, d.name
    FROM public.districts d
    JOIN public.states s ON s.id = d.state_id
    WHERE s.code = 'TN'
)
INSERT INTO public.warehouse_serviceability (
    warehouse_id, district_id, priority, estimated_delivery_days, base_shipping_fee, is_active
)
SELECT wh.id, td.id, svc.priority, svc.eta_days, svc.shipping_fee, TRUE
FROM (
    VALUES
        ('TN-CHN-01', 'Chennai', 1, 1, 30.00),
        ('TN-CHN-01', 'Kancheepuram', 1, 2, 35.00),
        ('TN-CHN-01', 'Vellore', 1, 2, 40.00),
        ('TN-CHN-01', 'Thanjavur', 2, 3, 50.00),
        ('TN-CBE-01', 'Coimbatore', 1, 1, 30.00),
        ('TN-CBE-01', 'Erode', 1, 2, 35.00),
        ('TN-CBE-01', 'Tiruppur', 1, 2, 35.00),
        ('TN-CBE-01', 'Salem', 1, 2, 40.00),
        ('TN-CBE-01', 'Karur', 1, 2, 40.00),
        ('TN-MDU-01', 'Madurai', 1, 1, 30.00),
        ('TN-MDU-01', 'Dindigul', 1, 2, 35.00),
        ('TN-MDU-01', 'Tiruchirappalli', 1, 2, 40.00),
        ('TN-MDU-01', 'Thanjavur', 1, 2, 40.00),
        ('TN-MDU-01', 'Tirunelveli', 1, 2, 45.00),
        ('TN-MDU-01', 'Thoothukudi', 1, 2, 45.00),
        ('TN-MDU-01', 'Kanyakumari', 1, 3, 50.00)
) AS svc(wh_code, district_name, priority, eta_days, shipping_fee)
JOIN public.warehouses wh ON wh.code = svc.wh_code
JOIN tn_districts td ON td.name = svc.district_name
ON CONFLICT (warehouse_id, district_id) DO UPDATE
SET priority = EXCLUDED.priority,
    estimated_delivery_days = EXCLUDED.estimated_delivery_days,
    base_shipping_fee = EXCLUDED.base_shipping_fee,
    is_active = TRUE;

-- 7. Baseline Product Categories for Tamil Nadu Rural Producers
INSERT INTO public.categories (name, slug, description, default_gst_rate, default_commission_rate, is_active)
VALUES
    ('Spices & Condiments', 'spices-condiments', 'Turmeric, pepper, cardamom, and traditional spice blends', 5.00, 8.00, TRUE),
    ('Cold-Pressed Oils & Ghee', 'cold-pressed-oils-ghee', 'Chekku sesame, groundnut, coconut oils and farm ghee', 5.00, 8.00, TRUE),
    ('Millets, Rice & Grains', 'millets-rice-grains', 'Traditional Tamil Nadu rice varieties and small millets', 0.00, 6.00, TRUE),
    ('Palm Jaggery & Natural Sweeteners', 'palm-jaggery-sweeteners', 'Karupatti, panangalkandu, and natural cane jaggery', 5.00, 8.00, TRUE),
    ('Handloom & Textiles', 'handloom-textiles', 'Kanchipuram silk, Madurai sungudi, Karur home textiles', 5.00, 12.00, TRUE),
    ('Handicrafts & Pottery', 'handicrafts-pottery', 'Palm-leaf crafts, terracotta, cane, and bamboo goods', 12.00, 12.00, TRUE),
    ('Herbal & Personal Care', 'herbal-personal-care', 'Siddha-inspired soaps, hair oils, and herbal powders', 18.00, 12.00, TRUE)
ON CONFLICT (slug) DO UPDATE
SET name = EXCLUDED.name,
    description = EXCLUDED.description,
    default_gst_rate = EXCLUDED.default_gst_rate,
    default_commission_rate = EXCLUDED.default_commission_rate,
    is_active = TRUE;

COMMIT;

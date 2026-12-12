"""Job titles across every industry, in English and Egyptian Arabic (Wuzzuf-depth).

Loaded on every module update by jabjob.category._jabjob_load_titles(): new categories
and titles are added, existing ones get their Arabic name refreshed. Each title is a
jabjob.role with is_title=True (the 15 Cairo role templates keep their prompts and
questions; titles use the generic prompt). Format per title: 'English|Arabic'.
"""

# New categories (the first 23 are in data/jabjob_categories.xml): xmlid, English, Arabic, sequence
CATEGORIES = [
    ('cat_banking', 'Banking / Insurance', 'البنوك والتأمين', 95),
    ('cat_executive', 'Management / C-Level / Directors', 'الإدارة العليا والمديرين', 5),
    ('cat_project_mgmt', 'Project / Program Management', 'إدارة المشروعات', 155),
    ('cat_eng_mech_elec', 'Engineering - Mechanical / Electrical', 'هندسة ميكانيكا وكهربا', 151),
    ('cat_eng_energy', 'Engineering - Oil, Gas / Energy', 'هندسة البترول والطاقة', 152),
    ('cat_telecom', 'Engineering - Telecom / Networks', 'هندسة الاتصالات والشبكات', 153),
    ('cat_maintenance', 'Installation / Maintenance / Technicians', 'الصيانة والفنيين', 156),
    ('cat_pharma', 'Pharmaceutical', 'الأدوية والصيدلة', 75),
    ('cat_purchasing', 'Purchasing / Procurement', 'المشتريات', 165),
    ('cat_quality', 'Quality / Safety', 'الجودة والسلامة', 175),
    ('cat_science', 'R&D / Science / Labs', 'البحث العلمي والمعامل', 176),
    ('cat_writing', 'Writing / Editorial / Translation', 'الكتابة والترجمة', 115),
    ('cat_tourism', 'Tourism / Travel / Aviation', 'السياحة والسفر والطيران', 25),
    ('cat_fashion', 'Fashion / Textiles', 'الموضة والملابس', 195),
    ('cat_sports', 'Sports / Coaching', 'الرياضة والتدريب الرياضي', 205),
    ('cat_training', 'Training / Coaching', 'التدريب والتطوير', 135),
    ('cat_consulting', 'Strategy / Consulting / Analysis', 'الاستشارات والتحليل', 185),
    ('cat_agriculture', 'Agriculture / Veterinary', 'الزراعة والطب البيطري', 215),
    ('cat_household', 'Household / Childcare / Elderly care', 'العمالة المنزلية ورعاية الأطفال وكبار السن', 218),
    ('cat_government', 'NGO / Public sector', 'المنظمات والقطاع العام', 225),
]

TITLES = {
    'cat_executive': [
        'General Manager|مدير عام', 'Chief Executive Officer (CEO)|رئيس تنفيذي', 'Chief Operating Officer (COO)|مدير العمليات التنفيذي',
        'Chief Financial Officer (CFO)|المدير المالي التنفيذي', 'Managing Director|العضو المنتدب', 'Country Manager|مدير الفرع في البلد',
        'Operations Manager|مدير العمليات', 'Branch Manager|مدير فرع', 'Area Manager|مدير منطقة', 'Office Manager|مدير مكتب',
        'Business Unit Head|رئيس وحدة أعمال', 'Executive Director|مدير تنفيذي', 'Plant Manager|مدير مصنع',
    ],
    'cat_customer_service': [
        'Customer Service Representative|ممثل خدمة عملاء', 'Customer Support Specialist|أخصائي دعم العملاء',
        'Call Center Team Leader|تيم ليدر كول سنتر', 'Call Center Supervisor|مشرف كول سنتر', 'Technical Support Agent|دعم فني',
        'Customer Success Manager|مدير نجاح العملاء', 'Customer Care Officer|موظف رعاية عملاء', 'Live Chat Agent|خدمة عملاء شات',
        'Quality Assurance Agent (Call Center)|مراقب جودة مكالمات', 'Complaints Officer|موظف شكاوى', 'Customer Experience Manager|مدير تجربة العملاء',
        'Back Office Agent|باك أوفيس', 'Workforce Planner|مخطط قوى عاملة', 'German Speaking Agent|خدمة عملاء ألماني',
        'French Speaking Agent|خدمة عملاء فرنساوي', 'Italian Speaking Agent|خدمة عملاء إيطالي', 'Spanish Speaking Agent|خدمة عملاء إسباني',
    ],
    'cat_hospitality': [
        'Front Office Manager|مدير المكتب الأمامي', 'Night Auditor|نايت أوديتور', 'Concierge|كونسيرج', 'Bellboy / Porter|بيل بوي',
        'Housekeeping Attendant|عامل هاوس كيبنج', 'Housekeeping Supervisor|مشرف هاوس كيبنج', 'Executive Housekeeper|مدير هاوس كيبنج',
        'Room Attendant|عامل غرف', 'Reservations Agent|موظف حجوزات', 'Hotel Manager|مدير فندق', 'Hotel Sales Manager|مدير مبيعات فندق',
        'Laundry Attendant|عامل مغسلة', 'Lifeguard|منقذ', 'Spa Receptionist|استقبال سبا', 'Animation Team Member|أنيميشن',
        'Valet Parking Attendant|فاليه', 'Revenue Manager|مدير الإيرادات',
    ],
    'cat_food_beverage': [
        'Chef|شيف', 'Executive Chef|إكزكتيف شيف', 'Sous Chef|سو شيف', 'Chef de Partie|شيف دي بارتي', 'Commis Chef|كومي شيف',
        'Pastry Chef|شيف حلويات', 'Pizza Maker|بيتزا ميكر', 'Grill Cook|شيف مشويات', 'Line Cook|طباخ', 'Kitchen Steward|ستيوارد',
        'Restaurant Manager|مدير مطعم', 'Restaurant Supervisor|مشرف صالة', 'Captain Waiter|كابتن ويتر', 'Bartender|بارتندر',
        'Hostess|هوستس', 'Food Runner|رانر', 'Dishwasher|عامل غسيل أطباق', 'Café Manager|مدير كافيه', 'Shawarma Maker|شاورمجي',
        'Baker|خباز', 'Butcher|جزار', 'Catering Coordinator|منسق كيترينج', 'Food Safety Officer|مسؤول سلامة غذاء',
    ],
    'cat_retail': [
        'Store Manager|مدير محل', 'Assistant Store Manager|مساعد مدير محل', 'Shop Supervisor|مشرف محل', 'Sales Assistant|مساعد مبيعات',
        'Visual Merchandiser|فيجوال ميرشندايزر', 'Merchandiser|ميرشندايزر', 'Stock Controller|مراقب ستوك', 'Storekeeper|أمين مخزن',
        'Fashion Sales Consultant|مستشار مبيعات ملابس', 'Mobile Phones Sales|مبيعات موبايلات', 'Jewellery Sales|مبيعات مجوهرات',
        'Perfume Sales|مبيعات برفانات', 'Supermarket Cashier|كاشير سوبر ماركت', 'Packer|عامل تعبئة', 'Shelf Stacker|عامل رصّ',
        'E-commerce Coordinator|منسق تجارة إلكترونية', 'Category Manager|مدير فئة منتجات',
    ],
    'cat_sales': [
        'Sales Representative|مندوب مبيعات', 'Sales Executive|سيلز إكزكيوتيف', 'Sales Manager|مدير مبيعات', 'Sales Supervisor|مشرف مبيعات',
        'Key Account Manager|مدير حسابات رئيسية', 'Account Manager|مدير حسابات', 'Business Development Manager|مدير تطوير أعمال',
        'Business Development Executive|أخصائي تطوير أعمال', 'Inside Sales Representative|مبيعات داخلية', 'Field Sales Representative|مندوب مبيعات ميداني',
        'Medical Representative|مندوب دعاية طبية', 'Sales Engineer|مهندس مبيعات', 'Pre-sales Consultant|استشاري ما قبل البيع',
        'B2B Sales Specialist|أخصائي مبيعات شركات', 'Corporate Sales Executive|مبيعات شركات', 'Van Sales Representative|مندوب مبيعات بعربية',
        'Distributor Sales|مبيعات موزعين', 'Showroom Sales|مبيعات معرض', 'Car Sales Consultant|مستشار مبيعات سيارات',
        'Insurance Sales Agent|مندوب مبيعات تأمين', 'Sales Coordinator|منسق مبيعات', 'Sales Operations Specialist|أخصائي عمليات مبيعات',
    ],
    'cat_real_estate': [
        'Property Consultant|مستشار عقاري', 'Real Estate Broker|سمسار عقارات', 'Leasing Agent|موظف تأجير', 'Property Manager|مدير عقارات',
        'Real Estate Sales Manager|مدير مبيعات عقارية', 'Real Estate Marketing Specialist|أخصائي تسويق عقاري', 'Facility Manager|مدير مرافق',
        'Real Estate Valuer|مثمن عقاري', 'Customer Relations (Real Estate)|علاقات عملاء عقارات', 'Contracts Officer (Real Estate)|موظف عقود عقارية',
    ],
    'cat_healthcare': [
        'Doctor / Physician|طبيب', 'General Practitioner|ممارس عام', 'Dentist|طبيب أسنان', 'Pharmacist|صيدلي', 'Nurse|ممرض / ممرضة',
        'Head Nurse|رئيس تمريض', 'Nursing Assistant|مساعد تمريض', 'Physiotherapist|أخصائي علاج طبيعي', 'Lab Technician|فني معمل',
        'Radiology Technician|فني أشعة', 'Dental Assistant|مساعد طبيب أسنان', 'Nutritionist / Dietitian|أخصائي تغذية',
        'Psychologist|أخصائي نفسي', 'Speech Therapist|أخصائي تخاطب', 'Medical Secretary|سكرتيرة طبية', 'Clinic Coordinator|منسق عيادة',
        'Paramedic|مسعف', 'Optometrist|أخصائي بصريات', 'Medical Billing Specialist|أخصائي فواتير طبية', 'Medical Coder|مُكوّد طبي',
        'Hospital Administrator|مدير مستشفى', 'Infection Control Nurse|ممرض مكافحة عدوى', 'Anesthesia Technician|فني تخدير',
        'Veterinarian|طبيب بيطري',
    ],
    'cat_pharma': [
        'Product Specialist|أخصائي منتج', 'Pharmacy Assistant|مساعد صيدلي', 'Regulatory Affairs Specialist|أخصائي شؤون تسجيل',
        'Pharmacovigilance Officer|مسؤول يقظة دوائية', 'Clinical Research Associate|مساعد أبحاث إكلينيكية', 'QC Analyst (Pharma)|محلل رقابة جودة أدوية',
        'Production Pharmacist|صيدلي إنتاج', 'Medical Affairs Manager|مدير شؤون طبية', 'District Manager (Pharma)|مدير منطقة أدوية',
        'Hospital Pharmacist|صيدلي مستشفى',
    ],
    'cat_admin': [
        'Administrative Assistant|مساعد إداري', 'Executive Secretary|سكرتير تنفيذي', 'Secretary|سكرتير / سكرتيرة', 'Office Boy|أوفيس بوي',
        'Personal Assistant|مساعد شخصي', 'Executive Assistant|مساعد تنفيذي', 'Data Entry Clerk|مدخل بيانات', 'Archive Clerk|موظف أرشيف',
        'Document Controller|مراقب مستندات', 'Office Administrator|إداري مكتب', 'Admin Supervisor|مشرف إداري', 'Courier / Messenger|مندوب مشاوير',
        'Government Relations Officer|مندوب علاقات حكومية', 'Typist|كاتب على الكمبيوتر',
    ],
    'cat_accounting': [
        'Accountant|محاسب', 'Senior Accountant|محاسب أول', 'Chief Accountant|رئيس حسابات', 'Financial Analyst|محلل مالي',
        'Financial Manager|مدير مالي', 'Auditor|مراجع حسابات', 'Internal Auditor|مراجع داخلي', 'Tax Accountant|محاسب ضرائب',
        'Cost Accountant|محاسب تكاليف', 'Accounts Payable Accountant|محاسب موردين', 'Accounts Receivable Accountant|محاسب عملاء',
        'Treasury Accountant|محاسب خزينة', 'Collector|محصل', 'Payroll Accountant|محاسب مرتبات', 'General Ledger Accountant|محاسب أستاذ عام',
        'Budget Analyst|محلل موازنات', 'Financial Controller|مراقب مالي', 'Bookkeeper|ماسك دفاتر', 'Credit Controller|مراقب ائتمان',
    ],
    'cat_banking': [
        'Bank Teller|صراف بنك', 'Personal Banker|مسؤول خدمة عملاء بنك', 'Relationship Manager|مدير علاقات', 'Credit Analyst|محلل ائتمان',
        'Loan Officer|موظف قروض', 'Branch Operations Officer|موظف عمليات فرع', 'Compliance Officer|مسؤول التزام', 'Risk Analyst|محلل مخاطر',
        'Investment Analyst|محلل استثمار', 'Insurance Underwriter|مكتتب تأمين', 'Claims Officer|موظف تعويضات', 'Actuary|خبير اكتواري',
        'Anti-Money Laundering Officer|مسؤول مكافحة غسل الأموال', 'Wealth Manager|مدير ثروات', 'Microfinance Officer|موظف تمويل متناهي الصغر',
    ],
    'cat_marketing': [
        'Marketing Specialist|أخصائي تسويق', 'Marketing Manager|مدير تسويق', 'Digital Marketing Specialist|أخصائي تسويق رقمي',
        'Social Media Specialist|أخصائي سوشيال ميديا', 'Social Media Moderator|مودريتور سوشيال ميديا', 'Content Creator|صانع محتوى',
        'SEO Specialist|أخصائي SEO', 'Performance Marketing Specialist|أخصائي إعلانات ممولة', 'Brand Manager|مدير براند',
        'Public Relations Specialist|أخصائي علاقات عامة', 'Marketing Coordinator|منسق تسويق', 'Market Research Analyst|محلل أبحاث سوق',
        'Trade Marketing Specialist|أخصائي تريد ماركتنج', 'Email Marketing Specialist|أخصائي تسويق بالإيميل', 'Influencer Marketing Specialist|أخصائي تسويق مؤثرين',
        'Media Buyer|ميديا باير', 'Account Executive (Agency)|أكاونت إكزكتيف وكالة', 'Growth Marketer|أخصائي نمو',
    ],
    'cat_media': [
        'Video Editor|مونتير', 'Videographer|مصور فيديو', 'Photographer|مصور فوتوغرافي', 'TV Presenter|مذيع تلفزيون',
        'Radio Presenter|مذيع راديو', 'Journalist|صحفي', 'Reporter|مراسل', 'Director|مخرج', 'Assistant Director|مساعد مخرج',
        'Producer|منتج', 'Sound Engineer|مهندس صوت', 'Lighting Technician|فني إضاءة', 'Makeup Artist|ميكب آرتيست', 'Stylist|ستايلست',
        'Voice Actor|معلق صوتي', 'Musician|موسيقي', 'Singer|مطرب', 'Dancer|راقص', 'Model|موديل', 'Extra (Background Actor)|كومبارس',
        'Casting Director|مدير اختيار ممثلين', 'Podcast Host|مقدم بودكاست', 'Motion Graphics Artist|موشن جرافيك',
    ],
    'cat_events': [
        'Event Coordinator|منسق إيفنتات', 'Event Manager|مدير إيفنتات', 'Wedding Planner|منظم أفراح', 'Exhibition Staff|طاقم معارض',
        'Hostess (Events)|هوستس إيفنتات', 'Usher|أشر', 'Mystery Shopper|متسوق خفي', 'Sampling Promoter|مروج عينات',
        'Event Photographer|مصور إيفنتات', 'Stage Manager|مدير مسرح', 'MC / Event Host|مقدم حفلات', 'Field Activation Supervisor|مشرف أكتيفيشن',
    ],
    'cat_education': [
        'English Teacher|مدرس إنجليزي', 'Arabic Teacher|مدرس عربي', 'Math Teacher|مدرس رياضيات', 'Science Teacher|مدرس علوم',
        'French Teacher|مدرس فرنساوي', 'German Teacher|مدرس ألماني', 'Physics Teacher|مدرس فيزياء', 'Chemistry Teacher|مدرس كيمياء',
        'Biology Teacher|مدرس أحياء', 'Computer Teacher|مدرس كمبيوتر', 'KG Teacher|مدرسة KG', 'Nursery Teacher|مدرسة حضانة',
        'Teaching Assistant|مساعد مدرس', 'Special Needs Teacher|مدرس تربية خاصة', 'School Principal|مدير مدرسة',
        'Academic Coordinator|منسق أكاديمي', 'University Lecturer|محاضر جامعي', 'Teaching Assistant (University)|معيد',
        'Private Tutor|مدرس خصوصي', 'Online Tutor|مدرس أونلاين', 'Quran Teacher|محفظ قرآن', 'Music Teacher|مدرس موسيقى',
        'Art Teacher|مدرس رسم', 'PE Teacher|مدرس تربية رياضية', 'School Counselor|أخصائي اجتماعي مدرسي', 'Librarian|أمين مكتبة',
        'Admissions Officer|موظف قبول',
    ],
    'cat_training': [
        'Corporate Trainer|مدرب شركات', 'Soft Skills Trainer|مدرب مهارات شخصية', 'Sales Trainer|مدرب مبيعات', 'Technical Trainer|مدرب فني',
        'Training Coordinator|منسق تدريب', 'Instructional Designer|مصمم تعليمي', 'Life Coach|لايف كوتش', 'Language Instructor|مدرب لغات',
        'Training Manager|مدير تدريب', 'E-learning Developer|مطور تعليم إلكتروني',
    ],
    'cat_it': [
        'Software Engineer|مهندس برمجيات', 'Frontend Developer|مطور فرونت إند', 'Backend Developer|مطور باك إند', 'Full Stack Developer|مطور فول ستاك',
        'Mobile Developer (Android)|مطور أندرويد', 'Mobile Developer (iOS)|مطور iOS', 'Flutter Developer|مطور فلاتر', 'React Developer|مطور React',
        'PHP Developer|مطور PHP', '.NET Developer|مطور ‎.NET', 'Java Developer|مطور جافا', 'Python Developer|مطور بايثون',
        'Odoo Developer|مطور أودو', 'ERP Consultant|استشاري ERP', 'Data Analyst|محلل بيانات', 'Data Scientist|عالم بيانات',
        'Data Engineer|مهندس بيانات', 'AI / Machine Learning Engineer|مهندس ذكاء اصطناعي', 'DevOps Engineer|مهندس DevOps',
        'Cloud Engineer|مهندس سحابة', 'QA / Software Tester|مختبر برمجيات', 'UI/UX Designer|مصمم UI/UX', 'Product Manager|مدير منتج',
        'Project Manager (IT)|مدير مشروع تقني', 'Scrum Master|سكرم ماستر', 'Business Analyst|محلل أعمال', 'System Administrator|مدير أنظمة',
        'Network Administrator|مدير شبكات', 'IT Support Specialist|أخصائي دعم IT', 'Help Desk Technician|فني هيلب ديسك',
        'Cybersecurity Analyst|محلل أمن سيبراني', 'Database Administrator|مدير قواعد بيانات', 'Game Developer|مطور ألعاب',
        'WordPress Developer|مطور ووردبريس', 'Technical Lead|تيك ليد', 'CTO|مدير التكنولوجيا', 'IT Manager|مدير IT',
        'Salesforce Developer|مطور سيلزفورس', 'SAP Consultant|استشاري SAP', 'Embedded Systems Engineer|مهندس نظم مدمجة',
    ],
    'cat_engineering': [
        'Civil Engineer|مهندس مدني', 'Site Engineer|مهندس موقع', 'Structural Engineer|مهندس إنشائي', 'Architect|مهندس معماري',
        'Interior Designer|مصمم ديكور', 'Quantity Surveyor|مهندس حصر', 'Technical Office Engineer|مهندس مكتب فني', 'Planning Engineer|مهندس تخطيط',
        'Construction Manager|مدير إنشاءات', 'Surveyor|مساح', 'Draftsman (AutoCAD)|رسام أوتوكاد', 'Foreman|ملاحظ / فورمان',
        'Landscape Architect|مهندس لاندسكيب', 'Road Engineer|مهندس طرق', 'Finishing Engineer|مهندس تشطيبات', 'MEP Engineer|مهندس MEP',
        'Geotechnical Engineer|مهندس جيوتقني', 'Urban Planner|مخطط عمراني', 'Construction Worker|عامل بناء', 'Mason|بنّاء',
        'Carpenter|نجار', 'Painter|نقاش', 'Plumber|سباك', 'Tiler|مبلّط / سيراميكجي', 'Steel Fixer|حداد مسلح',
    ],
    'cat_eng_mech_elec': [
        'Mechanical Engineer|مهندس ميكانيكا', 'Electrical Engineer|مهندس كهربا', 'HVAC Engineer|مهندس تكييف', 'Maintenance Engineer|مهندس صيانة',
        'Mechatronics Engineer|مهندس ميكاترونكس', 'Automotive Engineer|مهندس سيارات', 'Power Engineer|مهندس قوى', 'Electronics Engineer|مهندس إلكترونيات',
        'Biomedical Engineer|مهندس أجهزة طبية', 'Instrumentation Engineer|مهندس أجهزة قياس', 'Fire Fighting Engineer|مهندس إطفاء',
        'Elevator Engineer|مهندس مصاعد', 'Design Engineer|مهندس تصميم', 'Industrial Engineer|مهندس صناعي', 'Chemical Engineer|مهندس كيميائي',
    ],
    'cat_eng_energy': [
        'Petroleum Engineer|مهندس بترول', 'Drilling Engineer|مهندس حفر', 'Reservoir Engineer|مهندس مكامن', 'Process Engineer|مهندس عمليات',
        'Solar Energy Engineer|مهندس طاقة شمسية', 'Renewable Energy Specialist|أخصائي طاقة متجددة', 'Pipeline Engineer|مهندس خطوط أنابيب',
        'Geologist|جيولوجي', 'HSE Engineer (Oil & Gas)|مهندس سلامة بترول', 'Wind Turbine Technician|فني توربينات رياح',
    ],
    'cat_telecom': [
        'Telecom Engineer|مهندس اتصالات', 'Network Engineer|مهندس شبكات', 'RF Engineer|مهندس RF', 'Fiber Optic Technician|فني فايبر',
        'NOC Engineer|مهندس NOC', 'Transmission Engineer|مهندس إرسال', 'Low Current Engineer|مهندس تيار خفيف', 'CCTV Technician|فني كاميرات مراقبة',
    ],
    'cat_maintenance': [
        'Electrician|كهربائي', 'AC Technician|فني تكييف', 'Mechanic|ميكانيكي', 'Car Mechanic|ميكانيكي سيارات', 'Welder|لحام',
        'Maintenance Technician|فني صيانة', 'Mobile Repair Technician|فني صيانة موبايلات', 'Computer Technician|فني كمبيوتر',
        'Elevator Technician|فني مصاعد', 'Refrigeration Technician|فني تبريد', 'Generator Technician|فني مولدات', 'Lathe Operator|خراط',
        'Aluminium Fabricator|فني ألوميتال', 'Glass Installer|فني زجاج', 'Upholsterer|منجد', 'Handyman|عامل صيانة عامة',
        'Car Electrician|كهربائي سيارات', 'Tyre Technician|فني كاوتش', 'Car Washer|عامل غسيل سيارات', 'Locksmith|فني أقفال',
    ],
    'cat_logistics': [
        'Delivery Driver|سائق توصيل', 'Motorcycle Courier|طيار دليفري', 'Private Driver|سائق خاص', 'Truck Driver|سائق نقل ثقيل',
        'Bus Driver|سائق أتوبيس', 'Forklift Operator|سائق كلارك', 'Warehouse Worker|عامل مخزن', 'Warehouse Supervisor|مشرف مخازن',
        'Warehouse Manager|مدير مخازن', 'Logistics Coordinator|منسق لوجستيات', 'Supply Chain Specialist|أخصائي سلاسل إمداد',
        'Supply Chain Manager|مدير سلاسل إمداد', 'Import / Export Specialist|أخصائي استيراد وتصدير', 'Customs Clearance Officer|مخلص جمركي',
        'Shipping Coordinator|منسق شحن', 'Fleet Manager|مدير أسطول', 'Dispatcher|موزع رحلات', 'Inventory Controller|مراقب مخزون',
        'Demand Planner|مخطط طلب', 'Freight Forwarder|وكيل شحن', 'Picker / Packer|عامل تجهيز طلبات', 'Loader|عامل تحميل',
        'Ride-hailing Captain|كابتن توصيل ركاب',
    ],
    'cat_purchasing': [
        'Purchasing Specialist|أخصائي مشتريات', 'Purchasing Manager|مدير مشتريات', 'Procurement Officer|مسؤول مشتريات', 'Buyer|مشتري',
        'Sourcing Specialist|أخصائي توريد', 'Tender Specialist|أخصائي مناقصات', 'Vendor Manager|مدير موردين', 'Purchasing Coordinator|منسق مشتريات',
    ],
    'cat_manufacturing': [
        'Production Engineer|مهندس إنتاج', 'Production Supervisor|مشرف إنتاج', 'Production Manager|مدير إنتاج', 'Machine Operator|مشغل ماكينة',
        'Production Worker|عامل إنتاج', 'CNC Operator|مشغل CNC', 'Planning Engineer (Production)|مهندس تخطيط إنتاج', 'Line Leader|رئيس خط',
        'Packaging Operator|مشغل تعبئة', 'Printing Machine Operator|مشغل ماكينة طباعة', 'Injection Moulding Technician|فني حقن بلاستيك',
        'Tailor|ترزي', 'Sewing Machine Operator|خياط ماكينة', 'Food Production Worker|عامل إنتاج أغذية', 'Furniture Maker|صانع أثاث',
    ],
    'cat_quality': [
        'Quality Control Inspector|مراقب جودة', 'Quality Assurance Specialist|أخصائي توكيد جودة', 'Quality Manager|مدير جودة',
        'HSE Officer|مسؤول سلامة وصحة مهنية', 'Safety Engineer|مهندس سلامة', 'ISO Coordinator|منسق أيزو', 'Food Quality Specialist|أخصائي جودة أغذية',
        'Environmental Specialist|أخصائي بيئة',
    ],
    'cat_science': [
        'Chemist|كيميائي', 'Microbiologist|ميكروبيولوجي', 'Lab Analyst|محلل معمل', 'Research Assistant|مساعد باحث', 'Researcher|باحث',
        'Biotechnologist|أخصائي تكنولوجيا حيوية', 'Food Technologist|أخصائي تكنولوجيا أغذية', 'R&D Specialist|أخصائي بحث وتطوير',
    ],
    'cat_project_mgmt': [
        'Project Manager|مدير مشروع', 'Project Coordinator|منسق مشروع', 'Program Manager|مدير برنامج', 'PMO Specialist|أخصائي PMO',
        'Project Planner|مخطط مشروعات', 'Project Engineer|مهندس مشروع', 'Contracts Manager|مدير عقود',
    ],
    'cat_hr': [
        'HR Specialist|أخصائي موارد بشرية', 'HR Generalist|أخصائي موارد بشرية عام', 'HR Manager|مدير موارد بشرية', 'HR Business Partner|شريك أعمال HR',
        'Recruiter|أخصائي توظيف', 'Talent Acquisition Specialist|أخصائي استقطاب مواهب', 'Payroll Specialist|أخصائي مرتبات',
        'Personnel Officer|موظف شؤون عاملين', 'Compensation & Benefits Specialist|أخصائي أجور ومزايا', 'Training & Development Specialist|أخصائي تدريب وتطوير',
        'Employee Relations Specialist|أخصائي علاقات موظفين', 'HR Coordinator|منسق موارد بشرية', 'Organizational Development Specialist|أخصائي تطوير مؤسسي',
        'Time Keeper|مراقب حضور وانصراف',
    ],
    'cat_design': [
        'Graphic Designer|مصمم جرافيك', 'Art Director|آرت دايركتور', 'Creative Director|كرييتف دايركتور', 'Illustrator|رسام', 'Animator|أنيميتور',
        '3D Artist|مصمم 3D', 'Product Designer|مصمم منتجات', 'Fashion Designer|مصمم أزياء', 'Jewellery Designer|مصمم مجوهرات',
        'Packaging Designer|مصمم تغليف', 'Copywriter|كوبي رايتر', 'Visualizer|فيجواليزر', 'Calligrapher|خطاط',
    ],
    'cat_writing': [
        'Content Writer|كاتب محتوى', 'Editor|محرر', 'Translator (English–Arabic)|مترجم إنجليزي عربي', 'Interpreter|مترجم فوري',
        'Proofreader|مدقق لغوي', 'Technical Writer|كاتب تقني', 'Script Writer|كاتب سيناريو', 'Subtitler|مترجم ترجمة شاشة',
        'Arabic Content Writer|كاتب محتوى عربي', 'Ghostwriter|كاتب ظل',
    ],
    'cat_tourism': [
        'Tour Guide|مرشد سياحي', 'Travel Consultant|مستشار سفر', 'Ticketing Agent|موظف حجز تذاكر', 'Tour Operator|منظم رحلات',
        'Flight Attendant|مضيف / مضيفة طيران', 'Ground Staff|موظف خدمات أرضية', 'Pilot|طيار', 'Aircraft Technician|فني طائرات',
        'Diving Instructor|مدرب غطس', 'Safari Guide|مرشد سفاري', 'Visa Officer|موظف تأشيرات', 'Hajj & Umrah Coordinator|منسق حج وعمرة',
    ],
    'cat_fashion': [
        'Pattern Maker|باترونيست', 'Fashion Buyer|مشتري أزياء', 'Garment Technologist|فني ملابس', 'Embroidery Operator|مشغل تطريز',
        'Textile Engineer|مهندس نسيج', 'Shoe Maker|صانع أحذية', 'Alterations Tailor|ترزي تعديلات',
    ],
    'cat_beauty': [
        'Hairdresser|كوافير', 'Barber|حلاق', 'Nail Technician|فني أظافر', 'Beautician|أخصائي تجميل', 'Esthetician|أخصائي بشرة',
        'Spa Therapist|معالج سبا', 'Massage Therapist|أخصائي مساج', 'Personal Trainer|مدرب شخصي', 'Fitness Instructor|مدرب لياقة',
        'Yoga Instructor|مدرب يوجا', 'Gym Receptionist|استقبال جيم', 'Salon Manager|مدير صالون', 'Laser Technician|فني ليزر',
    ],
    'cat_sports': [
        'Football Coach|مدرب كرة قدم', 'Swimming Coach|مدرب سباحة', 'Tennis Coach|مدرب تنس', 'Padel Coach|مدرب بادل',
        'Martial Arts Coach|مدرب فنون قتالية', 'Sports Physiotherapist|أخصائي علاج طبيعي رياضي', 'Club Manager|مدير نادي',
        'Kids Sports Coach|مدرب رياضة أطفال', 'Referee|حكم',
    ],
    'cat_security': [
        'Security Guard|فرد أمن', 'Security Supervisor|مشرف أمن', 'Security Manager|مدير أمن', 'Bodyguard|حارس شخصي',
        'Cleaner|عامل نظافة', 'Cleaning Supervisor|مشرف نظافة', 'Gardener|جنايني', 'Building Caretaker|بواب / حارس عقار',
        'Pest Control Technician|فني مكافحة حشرات', 'Facility Coordinator|منسق مرافق', 'Fire Safety Officer|مسؤول إطفاء',
    ],
    'cat_legal': [
        'Lawyer|محامي', 'Legal Counsel|مستشار قانوني', 'Legal Advisor|مستشار قانوني داخلي', 'Paralegal|مساعد قانوني',
        'Legal Researcher|باحث قانوني', 'Contracts Specialist|أخصائي عقود', 'Corporate Lawyer|محامي شركات', 'Legal Secretary|سكرتير قانوني',
        'Notary Clerk|موظف توثيق',
    ],
    'cat_consulting': [
        'Management Consultant|استشاري إداري', 'Strategy Analyst|محلل استراتيجي', 'Business Consultant|استشاري أعمال',
        'Research Analyst|محلل أبحاث', 'Operations Analyst|محلل عمليات', 'Economist|اقتصادي', 'Statistician|إحصائي',
        'Feasibility Study Specialist|أخصائي دراسات جدوى', 'Investment Banker|مصرفي استثمار',
    ],
    'cat_agriculture': [
        'Agricultural Engineer|مهندس زراعي', 'Farm Manager|مدير مزرعة', 'Farm Worker|عامل زراعي', 'Veterinary Assistant|مساعد طبيب بيطري',
        'Poultry Technician|فني دواجن', 'Irrigation Technician|فني ري', 'Agronomist|أخصائي محاصيل', 'Fish Farm Technician|فني مزارع سمكية',
    ],
    'cat_household': [
        'Nanny|مربية أطفال', 'Babysitter|جليسة أطفال', 'Housekeeper|مدبرة منزل', 'Home Nurse|ممرضة منزلية', 'Elderly Caregiver|جليس مسنين',
        'Home Cook|طباخ منزلي', 'Family Driver|سائق عائلة', 'Domestic Helper|عاملة منزلية', 'Pet Sitter|جليس حيوانات أليفة',
    ],
    'cat_government': [
        'Program Officer (NGO)|مسؤول برامج', 'Community Mobilizer|ميسر مجتمعي', 'Social Worker|أخصائي اجتماعي', 'Monitoring & Evaluation Officer|مسؤول متابعة وتقييم',
        'Grant Writer|كاتب منح', 'Volunteer Coordinator|منسق متطوعين', 'Case Manager|مدير حالة', 'Fundraising Officer|مسؤول جمع تبرعات',
    ],
    'cat_other': [
        'Student / Internship|طالب / تدريب', 'Fresh Graduate|حديث تخرج', 'Freelancer|فريلانسر', 'General Worker|عامل', 'Other job|وظيفة أخرى',
    ],
}


def iter_titles():
    """(category xmlid, English, Arabic) for every title, in order."""
    for cat, rows in TITLES.items():
        for row in rows:
            en, ar = row.split('|', 1)
            yield cat, en.strip(), ar.strip()

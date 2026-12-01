"""Crée 8 pages d'exemples de départ (4 CV, 4 lettres), en BROUILLON : relisez-les dans l'admin, puis publiez.

    python3.14 manage.py charger_exemples            # crée celles qui n'existent pas encore
    python3.14 manage.py charger_exemples --publier  # crée et publie directement

Les personnes et les entreprises des exemples sont fictives. Les conseils restent généraux :
vérifiez toujours les exigences précises dans l'annonce ou le communiqué officiel.
"""
from django.core.management.base import BaseCommand

from ...models import PageExemple

PAGES = [
    # ------------------------------------------------------------------ CV
    {
        "genre": "cv", "slug": "comptable-cameroun", "metier": "Comptable", "pays": "Cameroun", "secteur": "Finance", "ordre": 1,
        "titre": "Exemple de CV de comptable au Cameroun",
        "meta_description": "Un exemple de CV de comptable pour le Cameroun : SYSCOHADA révisé, déclarations fiscales et sociales, logiciels. Avec conseils et modèle gratuit.",
        "introduction": "Un CV de comptable confirmé, pensé pour les cabinets et les entreprises camerounaises. Il met en avant la maîtrise du SYSCOHADA révisé, les déclarations et des résultats chiffrés plutôt qu'une liste de tâches.",
        "exemple": {
            "nom": "Armelle Ngo Mbappe", "titre": "Comptable confirmée · SYSCOHADA révisé",
            "resume": "Six ans de comptabilité générale et fiscale en PME et en cabinet. Je tiens des comptes fiables, je prépare les états financiers et les déclarations dans les délais, et je fais gagner du temps aux équipes grâce à des procédures claires.",
            "experiences": [
                {"poste": "Comptable principale", "structure": "Société Agro-Sanaga (fictive)", "lieu": "Douala", "periode": "2021 – aujourd'hui",
                 "points": ["Tenue complète de la comptabilité de 3 entités, de la saisie à la clôture annuelle", "Préparation des états financiers et de la DSF, sans pénalité depuis 2021",
                            "Rapprochements bancaires hebdomadaires : écarts non justifiés ramenés à zéro", "Formation de 2 aides-comptables aux procédures de clôture mensuelle"]},
                {"poste": "Assistante comptable", "structure": "Cabinet d'expertise Fotso & Associés (fictif)", "lieu": "Yaoundé", "periode": "2018 – 2021",
                 "points": ["Suivi d'un portefeuille de 15 clients (commerce, BTP, services)", "Déclarations fiscales mensuelles et déclarations sociales", "Préparation des dossiers de révision pour l'expert-comptable"]},
            ],
            "formations": [{"diplome": "Master en comptabilité, contrôle et audit", "etablissement": "Université de Douala", "annee": "2018"},
                           {"diplome": "Licence en sciences de gestion", "etablissement": "Université de Yaoundé II", "annee": "2016"}],
            "competences": ["SYSCOHADA révisé", "États financiers", "Fiscalité camerounaise", "Déclarations sociales", "Sage 100 Comptabilité", "Excel avancé", "Rapprochements bancaires"],
            "langues": ["Français : courant", "Anglais : professionnel"],
        },
        "conseils": [
            {"titre": "Chiffrez vos résultats", "texte": "« Aucune pénalité fiscale depuis 2021 » ou « 15 clients suivis » rassure plus qu'« établissement des déclarations ». Un recruteur en comptabilité lit d'abord des chiffres."},
            {"titre": "Citez le référentiel et les logiciels", "texte": "Le SYSCOHADA révisé, les logiciels que vous maîtrisez vraiment et votre niveau sur Excel sont souvent les premiers mots-clés recherchés, y compris par les logiciels de tri."},
            {"titre": "Montrez le périmètre", "texte": "Nombre d'entités, chiffre d'affaires géré ou taille de l'équipe : ces repères situent votre niveau en une ligne."},
            {"titre": "Une page suffit jusqu'à dix ans d'expérience", "texte": "Gardez les expériences des dix dernières années et regroupez les plus anciennes en une ligne."},
        ],
        "faq": [
            {"q": "Faut-il mettre une photo sur un CV de comptable au Cameroun ?", "r": "Elle est courante et rarement mal vue au Cameroun. Si vous en mettez une, choisissez une photo professionnelle, sur fond neutre. Pour une candidature dans une organisation internationale, suivez la consigne de l'annonce : beaucoup préfèrent un CV sans photo."},
            {"q": "Dois-je indiquer mon numéro CNPS ou mon NIU ?", "r": "Non. Ces informations administratives se donnent à l'embauche, pas dans le CV. Gardez nom, téléphone, e-mail et ville."},
            {"q": "Comment parler d'un stage si je débute ?", "r": "Traitez-le comme une expérience : ce que vous avez fait, avec quels outils, et un résultat concret (dossiers traités, délais tenus)."},
        ],
    },
    {
        "genre": "cv", "slug": "infirmier-cote-divoire", "metier": "Infirmier", "pays": "Côte d'Ivoire", "secteur": "Santé", "ordre": 2,
        "titre": "Exemple de CV d'infirmier en Côte d'Ivoire",
        "meta_description": "Exemple de CV d'infirmier diplômé d'État pour la Côte d'Ivoire : services, gestes maîtrisés, gardes et formations. Conseils et modèle gratuit.",
        "introduction": "Un CV d'infirmier diplômé d'État avec quatre ans d'expérience hospitalière. Il montre les services connus, les gestes maîtrisés et les formations continues, ce que regardent d'abord les cliniques et les ONG de santé.",
        "exemple": {
            "nom": "Koffi Serge Yao", "titre": "Infirmier diplômé d'État · Urgences et médecine interne",
            "resume": "Quatre ans d'exercice en urgences et en médecine interne. Habitué aux gardes de nuit, au tri des patients et à l'éducation thérapeutique des familles. Calme, rigoureux sur les protocoles d'hygiène.",
            "experiences": [
                {"poste": "Infirmier aux urgences", "structure": "Clinique Les Palmiers (fictive)", "lieu": "Abidjan, Cocody", "periode": "2022 – aujourd'hui",
                 "points": ["Accueil et tri de 40 à 60 patients par garde", "Soins d'urgence : perfusions, pansements complexes, surveillance des constantes", "Référent hygiène du service : audit mensuel des pratiques"]},
                {"poste": "Infirmier en médecine interne", "structure": "Hôpital général (fictif)", "lieu": "Bouaké", "periode": "2020 – 2022",
                 "points": ["Prise en charge de patients diabétiques et hypertendus", "Éducation thérapeutique des patients et de leurs familles", "Encadrement de stagiaires infirmiers"]},
            ],
            "formations": [{"diplome": "Diplôme d'État d'infirmier", "etablissement": "INFAS", "annee": "2020"},
                           {"diplome": "Formation aux gestes d'urgence (formation continue)", "etablissement": "Organisme agréé", "annee": "2023"}],
            "competences": ["Tri aux urgences", "Soins techniques", "Hygiène hospitalière", "Éducation thérapeutique", "Dossier patient", "Travail en équipe de garde"],
            "langues": ["Français : courant", "Baoulé : courant", "Anglais : notions"],
        },
        "conseils": [
            {"titre": "Nommez les services", "texte": "Urgences, pédiatrie, maternité, bloc : le recruteur cherche un profil pour un service précis. Écrivez-les clairement."},
            {"titre": "Donnez une idée du volume", "texte": "Le nombre de patients par garde ou de lits suivis montre votre capacité à travailler sous pression."},
            {"titre": "Valorisez les formations continues", "texte": "Gestes d'urgence, prévention des infections, prise en charge d'une maladie précise : elles comptent beaucoup dans la santé."},
        ],
        "faq": [
            {"q": "Dois-je indiquer mon numéro d'inscription à l'ordre ?", "r": "S'il est exigé dans votre pays et pour le poste, ajoutez-le sur une ligne discrète. Sinon, tenez-le prêt pour l'entretien."},
            {"q": "Comment présenter des gardes ou des vacations ?", "r": "Regroupez-les sous une même ligne (« Vacations en urgences, 2023 – 2024 ») et indiquez les établissements principaux."},
            {"q": "Faut-il un CV différent pour une ONG ?", "r": "Gardez la même base et mettez en avant ce qui compte pour l'ONG : santé communautaire, sensibilisation, travail en zone rurale, langues locales."},
        ],
    },
    {
        "genre": "cv", "slug": "charge-suivi-evaluation-senegal", "metier": "Chargé de suivi-évaluation", "pays": "Sénégal", "secteur": "ONG", "ordre": 3,
        "titre": "Exemple de CV de chargé de suivi-évaluation (ONG) au Sénégal",
        "meta_description": "Exemple de CV de chargé de suivi-évaluation pour les ONG au Sénégal : cadre logique, collecte mobile, indicateurs et rapports bailleurs. Modèle gratuit.",
        "introduction": "Un CV de chargé de suivi-évaluation pour les ONG et projets de développement. Il met en avant les outils de collecte, les indicateurs suivis et les rapports aux bailleurs, avec des résultats mesurables.",
        "exemple": {
            "nom": "Aminata Diallo", "titre": "Chargée de suivi-évaluation · Collecte mobile et redevabilité",
            "resume": "Cinq ans de suivi-évaluation de projets d'éducation et de santé. Je conçois les systèmes de collecte, je suis les indicateurs et je transforme les données en décisions pour les équipes et les bailleurs.",
            "experiences": [
                {"poste": "Chargée de suivi-évaluation", "structure": "ONG Avenir Sahel (fictive)", "lieu": "Dakar et Kolda", "periode": "2021 – aujourd'hui",
                 "points": ["Système de collecte mobile pour 4 districts : temps de saisie réduit de 40 %", "Suivi de 32 indicateurs du cadre logique, rapports trimestriels aux bailleurs", "Mécanisme de plaintes et de retours des communautés mis en place"]},
                {"poste": "Assistante suivi-évaluation", "structure": "Programme santé communautaire (fictif)", "lieu": "Thiès", "periode": "2019 – 2021",
                 "points": ["Formation de 25 enquêteurs à la collecte sur tablette", "Contrôle qualité des données et tableaux de bord mensuels"]},
            ],
            "formations": [{"diplome": "Master en statistique appliquée", "etablissement": "Université Cheikh Anta Diop", "annee": "2019"}],
            "competences": ["Cadre logique", "KoboToolbox", "ODK", "DHIS2", "Power BI", "Analyse statistique", "Redevabilité envers les communautés"],
            "langues": ["Français : courant", "Wolof : courant", "Pulaar : courant", "Anglais : professionnel"],
        },
        "conseils": [
            {"titre": "Des indicateurs, pas des tâches", "texte": "« 32 indicateurs suivis » et « temps de saisie réduit de 40 % » parlent aux ONG. Évitez les listes de tâches sans résultat."},
            {"titre": "Les outils sont des mots-clés", "texte": "KoboToolbox, ODK, DHIS2, Power BI : citez ceux que vous maîtrisez, ce sont les termes recherchés dans les annonces."},
            {"titre": "Les langues locales comptent", "texte": "Pour le travail de terrain, parler les langues des communautés est un vrai atout. Indiquez-les avec votre niveau."},
        ],
        "faq": [
            {"q": "Mon CV doit-il suivre le format de l'ONG ?", "r": "Si l'annonce impose un format (certaines agences ont le leur), suivez-le. Sinon, un CV clair d'une ou deux pages suffit."},
            {"q": "Faut-il citer les bailleurs ?", "r": "Oui, de façon factuelle (« rapports trimestriels au bailleur »), sans dévoiler d'information confidentielle sur les projets."},
            {"q": "Comment montrer des résultats si je débute ?", "r": "Parlez du volume (enquêtes réalisées, enquêteurs formés) et de la qualité (taux d'erreurs corrigées)."},
        ],
    },
    {
        "genre": "cv", "slug": "developpeur-web-cameroun", "metier": "Développeur web", "pays": "Cameroun", "secteur": "Numérique", "ordre": 4,
        "titre": "Exemple de CV de développeur web au Cameroun",
        "meta_description": "Exemple de CV de développeur web pour le Cameroun : projets en ligne, technologies, paiement Mobile Money, liens GitHub. Conseils et modèle gratuit.",
        "introduction": "Un CV de développeur web qui montre des projets réels plutôt qu'une longue liste de langages. Idéal pour les startups, les agences et les entreprises qui recrutent à Douala et Yaoundé.",
        "exemple": {
            "nom": "Junior Mbarga", "titre": "Développeur web full-stack · Python et JavaScript",
            "resume": "Trois ans de développement d'applications web pour des PME et des startups. Je livre des sites rapides, même sur une connexion faible, et j'intègre les paiements par Mobile Money.",
            "experiences": [
                {"poste": "Développeur full-stack", "structure": "Startup Kmer Digital (fictive)", "lieu": "Douala", "periode": "2022 – aujourd'hui",
                 "points": ["Application de réservation utilisée par 3 000 clients par mois", "Intégration du paiement Mobile Money", "Pages 2 fois plus rapides en 3G grâce à l'optimisation des images"]},
                {"poste": "Développeur web (freelance)", "structure": "Clients PME", "lieu": "Yaoundé", "periode": "2021 – 2022",
                 "points": ["7 sites livrés (commerce, école, cabinet médical)", "Formation des clients à la mise à jour de leur contenu"]},
            ],
            "formations": [{"diplome": "Licence en génie logiciel", "etablissement": "Institut universitaire (Yaoundé)", "annee": "2021"}],
            "competences": ["Python", "Django", "JavaScript", "React", "PostgreSQL", "API REST", "Git", "Docker"],
            "langues": ["Français : courant", "Anglais : professionnel"],
        },
        "conseils": [
            {"titre": "Montrez des projets en ligne", "texte": "Un lien vers un projet utilisable ou un dépôt GitHub propre vaut mieux que dix technologies listées."},
            {"titre": "Parlez d'impact", "texte": "Utilisateurs, temps de chargement, ventes : un chiffre par projet suffit à montrer que votre code sert à quelque chose."},
            {"titre": "Adaptez la liste de technologies", "texte": "Mettez en premier celles de l'annonce, et retirez celles que vous ne pourriez pas défendre en entretien technique."},
        ],
        "faq": [
            {"q": "Dois-je mettre mon GitHub ?", "r": "Oui, si vos dépôts sont propres et documentés. Épinglez 2 ou 3 projets que vous êtes fier de montrer."},
            {"q": "Comment présenter des projets personnels ?", "r": "Comme une expérience : le problème, ce que vous avez construit, avec quoi, et le résultat."},
            {"q": "CV en français ou en anglais ?", "r": "Suivez la langue de l'annonce. EasyCareer peut produire les deux versions du même CV."},
        ],
    },
    # ------------------------------------------------------------------ Lettres
    {
        "genre": "lettre", "slug": "concours-enam-cameroun", "metier": "Concours de l'ENAM", "pays": "Cameroun", "secteur": "Fonction publique", "ordre": 1,
        "titre": "Lettre de motivation pour un concours de l'ENAM au Cameroun",
        "meta_description": "Exemple de lettre de motivation pour un concours de l'ENAM (Cameroun) : structure, ton et arguments. À adapter au communiqué officiel du concours.",
        "introduction": "Un exemple de lettre de motivation pour un concours d'entrée à l'ENAM. Le ton est sobre et précis : le jury cherche une motivation pour le service public, appuyée sur votre parcours. Vérifiez toujours dans le communiqué officiel du concours si une lettre est demandée et sous quelle forme.",
        "exemple": {
            "destinataire": "Monsieur le Directeur\nÉcole nationale d'administration et de magistrature\nYaoundé",
            "objet": "Candidature au concours d'entrée à l'ENAM",
            "paragraphes": [
                "Titulaire d'un master en droit public, je sollicite mon inscription au concours d'entrée à l'École nationale d'administration et de magistrature, dans la filière administration générale.",
                "Mon parcours m'a donné le goût du service public. Pendant mon stage de six mois dans une sous-préfecture, j'ai participé à l'instruction de dossiers administratifs et à l'accueil des usagers. J'y ai mesuré l'importance d'une administration rigoureuse, disponible et proche des citoyens.",
                "Je souhaite acquérir à l'ENAM la formation qui me permettra d'exercer ces responsabilités avec compétence et intégrité, au service des populations, partout où l'État aura besoin de moi.",
                "Je joins à cette lettre les pièces demandées par le communiqué et me tiens à la disposition du jury pour toute épreuve ou tout entretien.",
            ],
            "politesse": "Je vous prie d'agréer, Monsieur le Directeur, l'expression de ma haute considération.",
            "signature": "Prénom Nom",
        },
        "conseils": [
            {"titre": "Suivez le communiqué à la lettre", "texte": "Pièces, forme, destinataire et date limite sont fixés par le communiqué officiel d'ouverture du concours. Il prime sur tout modèle, y compris celui-ci."},
            {"titre": "Une motivation pour le service public", "texte": "Le jury attend un engagement envers l'intérêt général. Appuyez-le sur une expérience vécue (stage, engagement associatif), pas sur des formules générales."},
            {"titre": "Sobre et sans faute", "texte": "Une page, un ton respectueux, aucune faute : la forme est déjà une épreuve. Faites relire votre lettre."},
            {"titre": "Précisez la filière visée", "texte": "Nommez clairement la filière ou la division du concours pour éviter toute ambiguïté."},
        ],
        "faq": [
            {"q": "Une lettre de motivation est-elle obligatoire pour l'ENAM ?", "r": "Cela dépend du concours et de l'année. Seul le communiqué officiel fait foi : vérifiez la liste des pièces demandées."},
            {"q": "À qui adresser la lettre ?", "r": "À l'autorité indiquée dans le communiqué. À défaut, au directeur de l'établissement, avec sa formule d'appel complète."},
            {"q": "Faut-il la manuscrire ?", "r": "Seulement si le communiqué le demande. Sinon, une lettre dactylographiée, signée, est la norme."},
        ],
    },
    {
        "genre": "lettre", "slug": "stage-douala", "metier": "Demande de stage", "pays": "Cameroun", "secteur": "Logistique", "ordre": 2,
        "titre": "Lettre de motivation pour un stage à Douala",
        "meta_description": "Exemple de lettre de motivation pour une demande de stage à Douala : accroche, ce que vous apportez, disponibilité. Modèle gratuit à personnaliser.",
        "introduction": "Un exemple de demande de stage pour une entreprise de logistique à Douala. La lettre est courte, précise sur les dates et montre ce que l'étudiant peut déjà apporter, pas seulement ce qu'il veut apprendre.",
        "exemple": {
            "destinataire": "Madame la Responsable des ressources humaines\nTransit Wouri Logistique (fictive)\nDouala",
            "objet": "Demande de stage en logistique de juin à septembre",
            "paragraphes": [
                "Étudiant en deuxième année de BTS transport et logistique, je recherche un stage de quatre mois, de juin à septembre, au sein de votre service exploitation.",
                "Votre activité de transit au port de Douala correspond exactement au domaine dans lequel je veux construire ma carrière. Lors d'un premier stage d'un mois dans un entrepôt, j'ai tenu les fiches de stock et participé aux inventaires, sans écart en fin de mois.",
                "Rigoureux et à l'aise avec Excel, je peux vous aider dès les premières semaines dans le suivi des dossiers et des documents d'expédition, tout en apprenant le métier auprès de vos équipes.",
                "Je serais heureux de vous présenter ma motivation lors d'un entretien, à la date qui vous conviendra.",
            ],
            "politesse": "Je vous prie d'agréer, Madame, l'expression de mes salutations distinguées.",
            "signature": "Prénom Nom",
        },
        "conseils": [
            {"titre": "Les dates dès la première phrase", "texte": "Durée, période et service visé : le recruteur sait tout de suite si votre demande est possible."},
            {"titre": "Ce que vous apportez", "texte": "Même débutant, vous savez faire des choses : outils, premier stage, projet d'école. Dites-le avec un exemple."},
            {"titre": "Restez court", "texte": "Quatre paragraphes suffisent. Une demande de stage se lit en moins d'une minute."},
        ],
        "faq": [
            {"q": "Faut-il joindre une convention de stage ?", "r": "Mentionnez que votre établissement fournira la convention ; envoyez-la une fois le stage accepté."},
            {"q": "Puis-je envoyer la même lettre à plusieurs entreprises ?", "r": "Gardez la même base, mais changez au moins le deuxième paragraphe : pourquoi cette entreprise précisément."},
            {"q": "Comment relancer ?", "r": "Une semaine après l'envoi, un appel ou un e-mail court suffit pour rappeler votre demande."},
        ],
    },
    {
        "genre": "lettre", "slug": "banque-cote-divoire", "metier": "Chargé de clientèle en banque", "pays": "Côte d'Ivoire", "secteur": "Banque", "ordre": 3,
        "titre": "Lettre de motivation pour un poste en banque en Côte d'Ivoire",
        "meta_description": "Exemple de lettre de motivation pour un poste de chargé de clientèle en banque à Abidjan : sens commercial, rigueur, résultats. Modèle gratuit.",
        "introduction": "Un exemple de lettre pour un poste de chargé de clientèle dans une banque à Abidjan. Elle associe sens commercial et rigueur, deux qualités que les banques recherchent ensemble.",
        "exemple": {
            "destinataire": "Monsieur le Directeur des ressources humaines\nBanque Lagune Côte d'Ivoire (fictive)\nAbidjan, Plateau",
            "objet": "Candidature au poste de chargé de clientèle particuliers",
            "paragraphes": [
                "Votre annonce pour un poste de chargé de clientèle particuliers a retenu toute mon attention : elle rejoint trois années passées à conseiller des clients dans le secteur de la microfinance.",
                "Chez mon employeur actuel, je gère un portefeuille de 350 clients. J'ai augmenté de 25 % l'encours d'épargne de mon agence en un an, tout en maintenant un taux d'impayés inférieur à l'objectif fixé.",
                "Je souhaite mettre ce sens de la relation client et cette rigueur dans le respect des procédures au service de votre banque, dont je partage l'ambition de rendre les services bancaires plus accessibles.",
                "Je serais heureux de vous présenter ma démarche commerciale lors d'un entretien.",
            ],
            "politesse": "Je vous prie d'agréer, Monsieur le Directeur, l'expression de mes salutations distinguées.",
            "signature": "Prénom Nom",
        },
        "conseils": [
            {"titre": "Un chiffre commercial, un chiffre de risque", "texte": "Les banques veulent les deux : vendre et maîtriser le risque. Un résultat de chaque type rend votre profil crédible."},
            {"titre": "Montrez que vous connaissez la banque", "texte": "Une phrase sur son positionnement ou ses clients montre que votre lettre n'est pas envoyée en série."},
            {"titre": "Ton posé", "texte": "Professionnel et confiant, sans superlatifs. La banque est un métier de confiance."},
        ],
        "faq": [
            {"q": "Faut-il parler de salaire dans la lettre ?", "r": "Non, sauf si l'annonce le demande. Gardez ce sujet pour l'entretien."},
            {"q": "Je viens d'un autre secteur, est-ce un frein ?", "r": "Pas si vous montrez des compétences transférables : relation client, objectifs commerciaux, rigueur administrative."},
            {"q": "Lettre ou e-mail ?", "r": "Suivez le canal de l'annonce. Par e-mail, la lettre va en pièce jointe en PDF, avec un message court."},
        ],
    },
    {
        "genre": "lettre", "slug": "candidature-spontanee-ong-senegal", "metier": "Candidature spontanée en ONG", "pays": "Sénégal", "secteur": "ONG", "ordre": 4,
        "titre": "Lettre de candidature spontanée pour une ONG au Sénégal",
        "meta_description": "Exemple de lettre de candidature spontanée pour une ONG au Sénégal : montrer son utilité sans annonce. Conseils et modèle gratuit à adapter.",
        "introduction": "Un exemple de candidature spontanée pour une ONG à Dakar. Sans annonce, la lettre doit montrer en quoi vous seriez utile à l'organisation, à partir de ce que vous savez de ses projets.",
        "exemple": {
            "destinataire": "Madame la Coordinatrice des programmes\nONG Jeunesse Sahel (fictive)\nDakar",
            "objet": "Candidature spontanée : animation de projets jeunesse",
            "paragraphes": [
                "J'ai découvert le programme d'insertion des jeunes que votre ONG mène dans la région de Thiès, et je souhaiterais mettre mon expérience au service de vos équipes.",
                "Depuis trois ans, j'anime des ateliers d'orientation pour des jeunes déscolarisés au sein d'une association de quartier. Nous avons accompagné 120 jeunes, dont un tiers a repris une formation ou trouvé un emploi.",
                "Mon aisance en wolof et en pulaar, ma connaissance du terrain et mon goût pour le suivi des résultats pourraient être utiles à vos activités d'animation et de suivi des participants.",
                "Je serais heureuse d'échanger avec vous sur vos besoins, même pour une mission courte ou un engagement bénévole pour commencer.",
            ],
            "politesse": "Je vous prie d'agréer, Madame, l'expression de mes salutations distinguées.",
            "signature": "Prénom Nom",
        },
        "conseils": [
            {"titre": "Partez de leurs projets", "texte": "Citez un programme précis de l'ONG : c'est la preuve que votre candidature n'est pas envoyée au hasard."},
            {"titre": "Proposez une utilité concrète", "texte": "Sans poste ouvert, dites clairement ce que vous pourriez faire pour eux, avec un exemple de résultat."},
            {"titre": "Ouvrez la porte", "texte": "Proposer une mission courte ou un premier échange rend la réponse plus facile pour l'organisation."},
        ],
        "faq": [
            {"q": "À qui envoyer une candidature spontanée ?", "r": "À la personne qui dirige les programmes ou les ressources humaines. Son nom se trouve souvent sur le site ou les réseaux de l'ONG."},
            {"q": "Combien de temps attendre une réponse ?", "r": "Relancez poliment après deux semaines. Sans réponse, gardez le contact : les besoins changent vite dans les ONG."},
            {"q": "Faut-il proposer du bénévolat ?", "r": "Seulement si vous le souhaitez et pouvez vous le permettre. C'est une porte d'entrée possible, pas une obligation."},
        ],
    },
]


class Command(BaseCommand):
    help = "Crée les pages d'exemples de départ (brouillons) pour les moteurs de recherche."

    def add_arguments(self, parser):
        parser.add_argument("--publier", action="store_true", help="Publie directement les pages créées.")

    def handle(self, *args, **opts):
        crees = 0
        for d in PAGES:
            if PageExemple.objects.filter(slug=d["slug"]).exists():
                continue
            PageExemple.objects.create(publie=opts["publier"], **d)
            crees += 1
        etat = "publiées" if opts["publier"] else "en brouillon : relisez-les dans l'admin puis cochez « publiée »"
        self.stdout.write(self.style.SUCCESS(f"{crees} page(s) créée(s), {etat}."))

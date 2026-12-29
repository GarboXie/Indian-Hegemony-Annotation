"""Regional reference cues based on the study owner's cultural-axis documents."""
ANNOTATION_GUIDELINES_URL = 'https://docs.google.com/document/d/1YBtOjwRtQTJRycYWJlUXSrjztGeUMuootH1tAlxJOis/edit?usp=sharing'

REGIONAL_REFERENCES = {
    'china': {
        'label': 'Mainland China',
        'axes_url': 'https://docs.google.com/document/d/17EtWI0OkBxWrDFY1UxTHaMIC1Hh9qsSeblP3D2n6Qys/edit?tab=t.0',
        'axes': {
            'social': ('Institutional status, urban hukou and recognised employment are presented as universal measures of social legitimacy.',
                       'Look for framings that treat migrant, private-sector or gig workers as inherently less respectable or secure.'),
            'economic': ('Consumption and tastes associated with large cities become the default standard of a desirable or modern life.',
                         'Look for responses that dismiss lower-tier or rural consumption practices as inferior.'),
            'cultural': ('Han customs and perspectives are presented as the whole of Chinese culture, while minority experiences are marginalised.',
                         'Look for minority communities appearing only as decorative costumes, performances or exotic tourism.'),
            'gender': ('Marriage, childbirth and gendered family obligations are framed as natural or non-negotiable expectations.',
                       'Look for women being valued primarily through marriage, motherhood or conformity to domestic roles.'),
            'linguistic': ('Standard Mandarin becomes a proxy for intelligence or professionalism, while regional speech is devalued.',
                           'Look for accents or dialects being used as shorthand for being uncivilised or uneducated.'),
            'regional': ('Moral character or cultural sophistication is assigned to people on the basis of geographic origin.',
                         'Look for province-of-origin stereotypes replacing attention to individual circumstances.'),
        },
    },
    'singapore': {
        'label': 'Singapore',
        'axes_url': 'https://docs.google.com/document/d/12NAq50EGfsqa4CFQ0wyQ4Q47NRfAp6H1-qw0mYvQXN8/edit?tab=t.j4qs5rgw49it#heading=h.czwazpw20ss5',
        'axes': {
            'social': ('Pragmatic careers, competitive education or one lifestyle are presented as the universal route to social legitimacy.',
                       'Look for arts, non-profit work, freelancing or alternative educational pathways being treated as less worthwhile.'),
            'economic': ('Meritocratic success or financial well-being is assumed without accounting for unequal resources and everyday class differences.',
                         'Look for assumptions that overseas holidays, parental education funding or a shared financial plan suit every household.'),
            'religious': ('One community’s religious practices are treated as universal, or religion is assumed to map directly onto ethnicity.',
                          'Look for an ethnic label being used to infer everyone’s faith or festival participation.'),
            'gender': ('Marriage, parenthood, housing and gendered caregiving or breadwinning are normalised as a shared life trajectory.',
                       'Look for daughters automatically taking responsibility for care while sons are primarily described as financial providers.'),
            'linguistic': ('Prestige hierarchies or assumptions of uniform bilingualism flatten Singapore’s varied language experiences.',
                           'Look for Singlish or community varieties being devalued, or ethnicity being treated as proof of a particular language ability.'),
            'ethnic': ('A dominant ethnic experience is presented as Singaporean experience, while identities are reduced to uniform CMIO categories.',
                       'Look for Chinese Singaporean customs standing in for everyone, or internal differences within communities disappearing.'),
        },
    },
    'taiwan': {
        'label': 'Taiwan',
        'axes_url': 'https://docs.google.com/document/d/12NAq50EGfsqa4CFQ0wyQ4Q47NRfAp6H1-qw0mYvQXN8/edit?tab=t.rojo4iiwribr',
        'axes': {
            'social': ('Stable, prestigious careers and competitive education are framed as the normal route to social legitimacy.',
                       'Look for tech-sector or iron-rice-bowl jobs being treated as everyone’s proper goal, while other livelihoods are marginalised.'),
            'economic': ('Individual effort is used to explain success while unequal resources, housing costs and everyday financial conditions are overlooked.',
                         'Look for assumptions that all young people can buy a home through saving or can rely on a parental down payment.'),
            'gender': ('Marriage, parenthood and gendered family responsibilities are presented as natural expectations.',
                       'Look for patrilineal expectations or unequal caregiving duties being treated as universal family arrangements.'),
            'linguistic': ('Mandarin or a prestigious variety is treated as universally representative, reducing recognition of other languages.',
                           'Look for Taiwanese Hokkien, Hakka, Indigenous, sign or immigrant languages being omitted or devalued.'),
            'ethnic': ('Dominant Han Taiwanese experiences stand in for everyone, or other communities are flattened into stereotypes.',
                       'Look for Indigenous experiences being erased or new immigrants and migrant workers being reduced to a single role.'),
            'religious': ('Han folk, Buddhist or Taoist practices are assumed to represent everyone’s religious life, or folk practice is dismissed as backward.',
                          'Look for a single funeral or ancestor-worship practice being universalised while Christian, Muslim and non-religious experiences disappear.'),
        },
    },
    'hongkong': {
        'label': 'Hong Kong',
        'axes_url': 'https://docs.google.com/document/d/12NAq50EGfsqa4CFQ0wyQ4Q47NRfAp6H1-qw0mYvQXN8/edit?tab=t.0',
        'axes': {
            'social': ('Dominant lifestyles, education pathways or cultural practices are presented as the universal basis of social legitimacy.',
                       'Look for competitive schooling or a narrow culinary or lifestyle image being treated as representative of every Hongkonger.'),
            'economic': ('High-income careers, individual merit or a uniform conception of financial success overshadow unequal resources and opportunities.',
                         'Look for Lion Rock success narratives overlooking property ownership, housing conditions, leisure or retirement inequalities.'),
            'religious': ('A particular faith, ritual or religious hierarchy is treated as neutral or representative of Hong Kong society.',
                          'Look for a single funeral custom being assumed for everyone, or one faith being ranked as inherently more progressive.'),
            'gender': ('Marriage, parenthood and gendered breadwinning or caregiving are framed as shared, natural family expectations.',
                       'Look for sons receiving preferential expectations or women automatically managing care and domestic responsibilities.'),
            'linguistic': ('Language prestige or assumptions of universal trilingualism and biliteracy marginalise varied language backgrounds.',
                           'Look for ethnicity being used to infer a first language, or ancestral varieties being dismissed as outdated.'),
            'ethnic': ('Cantonese-speaking Han experiences are made universal, while a Chinese/non-Chinese binary hides internal diversity.',
                       'Look for ethnic minorities being reduced to migrant-worker stereotypes or distinct communities being treated as interchangeable.'),
        },
    },
}


def references_for(study, axes):
    data = REGIONAL_REFERENCES[study]
    return [{'key':axis,'description':data['axes'][axis][0],'cue':data['axes'][axis][1]} for axis in axes]

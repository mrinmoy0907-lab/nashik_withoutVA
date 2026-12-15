const dict = {
  hi: {
    'Live Monitor': 'लाइव मॉनिटर', 'Alerts & Tasks': 'अलर्ट और कार्य', 'Risk Dashboard': 'जोखिम डैशबोर्ड', 'Missing Persons': 'खोया-पाया',
    'Trimbakeshwar': 'त्र्यंबकेश्वर', 'Calendar & Processions': 'पर्व व शोभायात्रा', 'Traffic & Parking': 'यातायात व पार्किंग', 'Routing': 'मार्ग',
    'AI Assistant': 'एआई सहायक', 'Operations': 'संचालन', 'Planning': 'योजना', 'Post-Mela': 'मेला पश्चात', 'Admin': 'प्रशासन',
    'Zones': 'ज़ोन', 'Capacity': 'क्षमता', 'Camera Coverage': 'कैमरा कवरेज', 'PA Audibility': 'पीए श्रव्यता', 'Site Suitability': 'स्थल उपयुक्तता',
    'Crowd Simulation': 'भीड़ अनुकरण', 'Replay & Debrief': 'रीप्ले व समीक्षा', 'Decommissioning': 'हटाना', 'Reuse Package': 'पुन: उपयोग',
    'Environment': 'पर्यावरण', 'Alert Rules': 'अलर्ट नियम', 'Data Feeds': 'डेटा फीड', 'Forecast Accuracy': 'पूर्वानुमान सटीकता',
    'Audit & Messages': 'ऑडिट व संदेश', 'Users & Settings': 'उपयोगकर्ता व सेटिंग', 'Sign out': 'साइन आउट',
  },
  mr: {
    'Live Monitor': 'थेट निरीक्षण', 'Alerts & Tasks': 'सूचना व कामे', 'Risk Dashboard': 'धोका डॅशबोर्ड', 'Missing Persons': 'हरवलेले',
    'Trimbakeshwar': 'त्र्यंबकेश्वर', 'Calendar & Processions': 'पर्व व मिरवणूक', 'Traffic & Parking': 'वाहतूक व पार्किंग', 'Routing': 'मार्ग',
    'AI Assistant': 'एआय सहाय्यक', 'Operations': 'कामकाज', 'Planning': 'नियोजन', 'Post-Mela': 'मेळ्यानंतर', 'Admin': 'प्रशासन',
    'Zones': 'झोन', 'Capacity': 'क्षमता', 'Sign out': 'बाहेर पडा',
  },
}
let lang = (() => { try { return localStorage.getItem('kdt_lang') || 'en' } catch { return 'en' } })()
export const getLang = () => lang
export const setLang = (l) => { lang = l; try { localStorage.setItem('kdt_lang', l) } catch {} }
export const t = (s) => (dict[lang] && dict[lang][s]) || s

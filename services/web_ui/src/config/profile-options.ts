export interface CatalogGroup {
  label: string;
  items: string[];
}
const groups = (catalog: Record<string, string>): CatalogGroup[] =>
  Object.entries(catalog).map(([label, items]) => ({
    label,
    items: items.split("|"),
  }));

// Suggestions only. Custom labels belong to the student's profile, never this catalog.
export const skillCatalog = groups({
  "Software & web":
    "Python|JavaScript|TypeScript|Java|C|C++|C#|Go|Rust|PHP|Ruby|HTML|CSS|React|Vue.js|Angular|Node.js|FastAPI|Django|Spring Boot",
  "Mobile & games":
    "Android development|iOS development|Kotlin|Swift|Flutter|React Native|Unity|Unreal Engine|Game design|3D modeling",
  "Data & AI":
    "SQL|Data analysis|Data visualization|Statistics|Machine learning|Deep learning|Natural language processing|Computer vision|Data engineering|Data cleaning|R|Pandas|TensorFlow|PyTorch|Power BI|Tableau",
  "Cloud & security":
    "Git|GitHub|Linux|Docker|Kubernetes|AWS|Microsoft Azure|Google Cloud|CI/CD|DevOps|Cybersecurity|Network security|Penetration testing|Cloud architecture|Database administration",
  "Design & research":
    "UI design|UX design|User research|Figma|Wireframing|Prototyping|Accessibility design|Graphic design|Illustration|Motion design|Design thinking|Usability testing",
  "Product & startups":
    "Product management|Product discovery|Market research|Business modeling|Customer interviews|Competitive analysis|MVP planning|Pricing strategy|Entrepreneurship|Go-to-market strategy|Pitching|Fundraising",
  "Marketing & sales":
    "Digital marketing|SEO|Content marketing|Social media marketing|Email marketing|Copywriting|Brand strategy|Sales|Negotiation|Customer relationship management|Community building|Growth marketing",
  "Finance & operations":
    "Accounting|Financial modeling|Budgeting|Bookkeeping|Investment analysis|Supply chain management|Logistics|Operations management|Procurement|Quality assurance|Process improvement|Risk management",
  "People & communication":
    "Project management|Agile|Scrum|Leadership|Teamwork|Public speaking|Technical writing|Creative writing|Presentation design|Problem solving|Critical thinking|Conflict resolution|Time management|Customer support",
  "Science & engineering":
    "Mathematics|Scientific research|Experimental design|Electronics|Circuit design|Embedded systems|Arduino|Raspberry Pi|Robotics|CAD|Mechanical design|Environmental analysis",
  "Education & care":
    "Teaching|Tutoring|Curriculum design|Instructional design|Mentoring|Learning assessment|Healthcare research|Nutrition|Psychology|Counseling skills",
  "Media & creative work":
    "Photography|Video production|Video editing|Audio editing|Podcast production|Animation|Music production|Storytelling|Journalism|Event planning",
  "Languages & services":
    "English communication|Urdu communication|Arabic communication|Translation|Localization|Legal research|Policy analysis|Human resources|Recruitment|Customer success",
});

export const interestCatalog = groups({
  Technology:
    "Software development|Web development|Mobile apps|Artificial intelligence|Machine learning|Data science|Cybersecurity|Cloud computing|Open source|Robotics|Internet of Things|Gaming|Blockchain|Human-computer interaction",
  "Business & entrepreneurship":
    "Startups|Entrepreneurship|Small businesses|E-commerce|Social enterprise|Product innovation|Business strategy|Marketing|Sales|Personal finance|Fintech|Investing|Creator economy",
  "Learning & careers":
    "Education|Online learning|Student productivity|Career development|Skill development|Language learning|STEM education|Research|Mentoring|Lifelong learning|Professional communities",
  "Health & wellbeing":
    "Healthcare|Mental wellbeing|Fitness|Nutrition|Healthy habits|Public health|Assistive technology|Medical technology|Sports|Work-life balance|Personal development",
  "Society & inclusion":
    "Accessibility|Inclusive design|Community development|Volunteering|Digital inclusion|Civic technology|Public services|Financial inclusion|Rural development|Gender equality|Social impact",
  "Environment & resources":
    "Climate technology|Sustainability|Renewable energy|Clean water|Waste reduction|Recycling|Conservation|Agriculture|Food systems|Urban farming|Circular economy|Energy efficiency",
  "Work & daily life":
    "Productivity|Team collaboration|Remote work|Automation|Personal organization|Smart homes|Home improvement|Shopping|Consumer services|Time management|Knowledge management",
  "Creative & culture":
    "Design|Art|Photography|Film|Music|Writing|Literature|Fashion|Crafts|Architecture|History|Culture|Digital media|Animation|Podcasts",
  "Cities & mobility":
    "Transportation|Travel|Tourism|Urban planning|Smart cities|Electric vehicles|Logistics|Road safety|Public transit|Housing|Local communities",
  "Trust & discovery":
    "Privacy|Digital safety|Information quality|Fact checking|Ethical AI|Responsible technology|Science communication|Citizen science|Open data|Policy|Law|Economics",
});

export const mlTrack = {
  trackTitle: 'Machine Learning Learning Path',
  trackDescription: 'Explore prerequisite topics and compare top-rated courses side by side. Click any node in the graph or hierarchy to filter matching courses.',
  graphNodes: [
    { id: 'python', label: 'Python', level: 0 },
    { id: 'stats', label: 'Statistics', level: 0 },
    { id: 'numpy', label: 'NumPy', level: 1 },
    { id: 'pandas', label: 'Pandas', level: 2 },
    { id: 'ml-intro', label: 'ML Intro', level: 3 },
    { id: 'neural-nets', label: 'Neural Nets', level: 4 }
  ],
  graphEdges: [
    { from: 'python', to: 'numpy' },
    { from: 'stats', to: 'numpy' },
    { from: 'numpy', to: 'pandas' },
    { from: 'pandas', to: 'ml-intro' },
    { from: 'ml-intro', to: 'neural-nets' }
  ],
  topics: [
    {
      id: 'foundations',
      title: 'Foundations',
      children: [
        { id: 'python', title: 'Python Programming', duration: '12h' },
        { id: 'stats', title: 'Statistics & Probability', duration: '10h' }
      ]
    },
    {
      id: 'data-stack',
      title: 'Data Stack',
      children: [
        { id: 'numpy', title: 'NumPy & Linear Algebra', duration: '8h' },
        { id: 'pandas', title: 'Pandas & Data Wrangling', duration: '14h' }
      ]
    },
    {
      id: 'ml-core',
      title: 'Machine Learning',
      children: [
        { id: 'ml-intro', title: 'Supervised Learning', duration: '18h' },
        {
          id: 'neural-nets',
          title: 'Deep Learning',
          duration: '24h',
          children: [
            { id: 'cnn', title: 'CNNs & Computer Vision', duration: '8h' },
            { id: 'nlp', title: 'NLP & Transformers', duration: '10h' }
          ]
        }
      ]
    }
  ],
  courses: [
    {
      id: 'ml-az',
      title: 'Machine Learning A-Z™: Hands-On Python & R',
      platform: 'Udemy',
      duration: '42.5h',
      alsScore: 9.2,
      rating: 4.5,
      reviewCount: 124500,
      level: 'Beginner',
      topics: ['Python', 'Regression', 'Clustering'],
      topicIds: ['python', 'ml-intro'],
      highlight: 'Excellent breadth with practical projects that build real intuition.'
    },
    {
      id: 'python-ds',
      title: 'Python for Data Science and Machine Learning',
      platform: 'Coursera',
      duration: '28h',
      alsScore: 8.7,
      rating: 4.4,
      reviewCount: 87300,
      level: 'Intermediate',
      topics: ['Pandas', 'Scikit-learn', 'Visualization'],
      topicIds: ['pandas', 'ml-intro'],
      highlight: 'Strong on data prep pipelines before model training.'
    },
    {
      id: 'deeplearning-ai',
      title: 'Deep Learning Specialization',
      platform: 'Coursera',
      duration: '120h',
      alsScore: 9.5,
      rating: 4.9,
      reviewCount: 210000,
      level: 'Advanced',
      topics: ['Neural Networks', 'CNN', 'Sequence Models'],
      topicIds: ['neural-nets', 'nlp'],
      highlight: 'Gold standard for neural network fundamentals with Andrew Ng.'
    },
    {
      id: 'stat-learning',
      title: 'Statistical Learning with Python',
      platform: 'edX',
      duration: '16h',
      alsScore: 8.4,
      rating: 4.3,
      reviewCount: 12400,
      level: 'Intermediate',
      topics: ['Statistics', 'Regression', 'Cross-validation'],
      topicIds: ['stats', 'ml-intro'],
      highlight: 'Rigorous theory paired with sklearn implementations.'
    },
    {
      id: 'numpy-bootcamp',
      title: 'NumPy Bootcamp: From Zero to Hero',
      platform: 'Udemy',
      duration: '9h',
      alsScore: 8.1,
      rating: 4.2,
      reviewCount: 8900,
      level: 'Beginner',
      topics: ['NumPy', 'Arrays', 'Broadcasting'],
      topicIds: ['numpy'],
      highlight: 'Fast-paced intro before jumping into ML libraries.'
    },
    {
      id: 'pandas-master',
      title: 'Pandas Masterclass',
      platform: 'LinkedIn Learning',
      duration: '11h',
      alsScore: 7.9,
      rating: 4.1,
      reviewCount: 5600,
      level: 'Intermediate',
      topics: ['Pandas', 'DataFrames', 'GroupBy'],
      topicIds: ['pandas'],
      highlight: 'Concise workplace-focused data manipulation patterns.'
    }
  ]
};

export const reviews = [
  {
    name: 'Alex Johnson',
    role: 'Computer Science Student',
    image: 'https://randomuser.me/api/portraits/men/32.jpg',
    text: "Coursito helped me find the perfect machine learning course that actually taught practical skills. The 'Actual Learning Score' feature saved me from wasting money on overhyped courses.",
    stars: 5
  },
  {
    name: 'Priya Patel',
    role: 'UX Design Professional',
    image: 'https://randomuser.me/api/portraits/women/44.jpg',
    text: "The AI recommendations were spot on! Found a UX design course that perfectly matched my skill level and learning goals. I've tried other platforms but nothing compares to the accuracy of Coursito.",
    stars: 5
  },
  {
    name: 'Marcus Chen',
    role: 'Web Developer',
    image: 'https://randomuser.me/api/portraits/men/22.jpg',
    text: 'The verified reviews make all the difference. I can trust that I\'m getting honest feedback about courses before investing my time and money. Coursito is now my go-to for all learning decisions.',
    stars: 4
  }
];

export const platforms = [
  { name: 'Udemy', logo: 'https://s.udemycdn.com/meta/default-meta-image-v2.png', courses: '3,500+' },
  { name: 'Coursera', logo: 'https://d3njjcbhbojbot.cloudfront.net/api/utilities/v1/imageproxy/https://coursera.s3.amazonaws.com/media/coursera-rebrand-logo-square.png', courses: '1,200+' },
  { name: 'edX', logo: 'https://www.edx.org/images/logos/edx-logo-elm.svg', courses: '850+' },
  { name: 'LinkedIn Learning', logo: 'https://cdn.lynda.com/static/landing/images/meta/linkedin-learning-banner-image-v2.jpg', courses: '2,100+' },
  { name: 'Pluralsight', logo: 'https://www.pluralsight.com/content/dam/pluralsight2/general/icons/light/ps-icon.png', courses: '700+' }
];

export const metrics = [
  { value: '50,000+', label: 'Scraped Reviews Potential' },
  { value: '8,400+', label: 'Online Courses Produced Each Year' },
  { value: '94%', label: 'Users find it hard to decide' },
  { value: '12,500+', label: 'Couses Go Defunct as Time Progresses' }
];


import React from 'react';
import { BeakerIcon, UsersIcon, LayoutGridIcon } from 'lucide-react';
const Navbar = () => {
  return <div className="bg-white border-b border-gray-200 shadow-sm">
      <div className="max-w-7xl mx-auto px-5 sm:px-6 lg:px-8">
        <div className="flex justify-between h-16">
          <div className="flex items-center">
            <div className="flex-shrink-0 flex items-center">
              <span className="text-xl font-bold text-gray-900">TRAIL Chat</span>
            </div>
          </div>
          <div className="flex items-center space-x-2">
            <NavItem icon={<BeakerIcon size={18} />} label="Setup Experiment" />
            <NavItem icon={<UsersIcon size={18} />} label="Join Chat" />
            <NavItem icon={<LayoutGridIcon size={18} />} label="Playground" isActive />
          </div>
        </div>
      </div>
    </div>;
};
const NavItem = ({
  icon,
  label,
  isActive = false
}) => {
  return <button className={`px-4 py-2 rounded-md text-sm font-medium flex items-center ${isActive ? 'bg-purple-50 text-purple-700' : 'text-gray-600 hover:bg-gray-50 hover:text-gray-900'}`}>
      <span className="mr-2">{icon}</span>
      <span>{label}</span>
    </button>;
};
export default Navbar;